"""
notifier.py
-----------
Mengirim notifikasi ke Telegram dan WhatsApp.

Perubahan dari versi sebelumnya:
- Semua fungsi kirim dikelompokkan dalam satu class Notifier
- Pengiriman notifikasi dilakukan di background thread
  → detection loop tidak tertahan menunggu HTTP request selesai
- Logging error lebih informatif
"""

import os
import time
import threading
import logging

import requests

import config
from sensors import SensorData

logger = logging.getLogger(__name__)


class Notifier:
    """
    Mengelola pengiriman notifikasi ke Telegram dan WhatsApp.
    Semua pengiriman dilakukan secara asynchronous (background thread)
    agar tidak memblokir detection loop.
    """

    def __init__(self):
        self._public_url = None

    def set_public_url(self, url: str):
        """Set URL ngrok setelah server aktif."""
        self._public_url = url

    @property
    def monitoring_link(self) -> str:
        return self._public_url or "Link belum tersedia"

    # ==========================================================
    # PUBLIC API — dipanggil dari detection loop
    # ==========================================================

    def send_fire_alert(self, image_path: str, sensor_data: SensorData, source: str):
        """
        Kirim notifikasi kebakaran (gambar + caption) ke Telegram dan WhatsApp.
        Berjalan di background thread agar tidak memblokir detection loop.
        """
        threading.Thread(
            target=self._send_all,
            args=(image_path, sensor_data, source),
            daemon=True
        ).start()

    def send_startup_message(self, sensor_status: dict):
        """Kirim pesan bahwa sistem sudah aktif."""
        threading.Thread(
            target=self._startup_all,
            args=(sensor_status,),
            daemon=True
        ).start()

    # ==========================================================
    # TELEGRAM
    # ==========================================================

    def _telegram_send_photo(self, photo_path: str, caption: str):
        url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendPhoto"
        try:
            with open(photo_path, "rb") as f:
                resp = requests.post(
                    url,
                    files={"photo": f},
                    data={"chat_id": config.TELEGRAM_CHAT_ID, "caption": caption},
                    timeout=15
                )
            if not resp.ok:
                logger.warning(f"Telegram photo error: {resp.text}")
        except Exception as e:
            logger.error(f"Telegram send photo gagal: {e}")

    def _telegram_send_text(self, text: str):
        url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
        try:
            resp = requests.post(
                url,
                data={"chat_id": config.TELEGRAM_CHAT_ID, "text": text},
                timeout=10
            )
            if not resp.ok:
                logger.warning(f"Telegram text error: {resp.text}")
        except Exception as e:
            logger.error(f"Telegram send text gagal: {e}")

    # ==========================================================
    # WHATSAPP
    # ==========================================================

    def _wa_upload_media(self, image_path: str) -> str | None:
        """Upload gambar ke WhatsApp Media API. Return media_id atau None."""
        url = f"https://graph.facebook.com/v18.0/{config.WA_PHONE_NUMBER_ID}/media"
        headers = {"Authorization": f"Bearer {config.WA_ACCESS_TOKEN}"}
        try:
            with open(image_path, "rb") as f:
                files = {
                    "file": (os.path.basename(image_path), f, "image/jpeg"),
                    "type": (None, "image/jpeg"),
                    "messaging_product": (None, "whatsapp"),
                }
                resp = requests.post(url, headers=headers, files=files, timeout=20)
            result = resp.json()
            media_id = result.get("id")
            if media_id:
                logger.info(f"✅ WA media uploaded: {media_id}")
                return media_id
            logger.warning(f"WA upload gagal: {result}")
            return None
        except Exception as e:
            logger.error(f"WA upload error: {e}")
            return None

    def _wa_send_text(self, message: str):
        url = f"https://graph.facebook.com/v18.0/{config.WA_PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {config.WA_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        }
        data = {
            "messaging_product": "whatsapp",
            "to": config.WA_TARGET_NUMBER,
            "type": "text",
            "text": {"body": message},
        }
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=10)
            if not resp.ok:
                logger.warning(f"WA text error: {resp.text}")
        except Exception as e:
            logger.error(f"WA send text gagal: {e}")

    def _wa_send_image(self, image_path: str, caption: str):
        media_id = self._wa_upload_media(image_path)
        if media_id is None:
            logger.warning("WA upload gagal — fallback ke teks.")
            self._wa_send_text(caption)
            return

        url = f"https://graph.facebook.com/v18.0/{config.WA_PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {config.WA_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        }
        data = {
            "messaging_product": "whatsapp",
            "to": config.WA_TARGET_NUMBER,
            "type": "image",
            "image": {"id": media_id, "caption": caption},
        }
        try:
            resp = requests.post(url, headers=headers, json=data, timeout=10)
            if not resp.ok:
                logger.warning(f"WA image error: {resp.text}")
        except Exception as e:
            logger.error(f"WA send image gagal: {e}")

    # ==========================================================
    # INTERNAL — dijalankan di background thread
    # ==========================================================

    def _build_alert_caption(self, sensor_data: SensorData, source: str) -> str:
        return (
            f"🔥 *WARNING: Api Terdeteksi!*\n"
            f"🌡️ Suhu   : {sensor_data.temperature:.1f}°C\n"
            f"💨 Asap   : {'YA' if sensor_data.smoke else 'TIDAK'}\n"
            f"📷 Sumber : {source}\n"
            f"🕒 Waktu  : {time.ctime()}\n"
            f"🌐 Monitor: {self.monitoring_link}"
        )

    def _send_all(self, image_path: str, sensor_data: SensorData, source: str):
        caption = self._build_alert_caption(sensor_data, source)
        self._telegram_send_photo(image_path, caption)
        self._wa_send_image(image_path, caption)

    def _startup_all(self, sensor_status: dict):
        dht_icon = "✅" if sensor_status.get("dht22") else "❌"
        mq2_icon = "✅" if sensor_status.get("mq2") else "❌"
        msg = (
            f"🚀 Fire Detection System Aktif\n"
            f"🌐 Monitor: {self.monitoring_link}\n"
            f"DHT22: {dht_icon} | MQ2: {mq2_icon}"
        )
        self._telegram_send_text(msg)
        self._wa_send_text(msg)
