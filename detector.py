"""
detector.py
-----------
Logic deteksi kebakaran: YOLOv8 inference + keputusan alert.

Perubahan dari versi sebelumnya:
- State sistem (fire_detected, last_sent, counter) dikelola dalam class,
  bukan variabel global — aman untuk multi-thread dengan Lock
- Loop deteksi tidak lagi bertanggung jawab atas notifikasi —
  dia hanya membuat keputusan dan memanggil notifier
- Overlay teks pada frame dilakukan di sini sebelum frame dikirim ke camera
"""

import os
import time
import logging
import threading

import cv2
from ultralytics import YOLO

import config
from sensors import SensorManager, SensorData
from camera import CameraManager
from notifier import Notifier

logger = logging.getLogger(__name__)


class FireDetector:
    """
    Menjalankan loop deteksi kebakaran secara terus-menerus di background thread.

    State yang dijaga:
    - fire_detected: apakah sedang ada api/bahaya (dibaca oleh Flask /data)
    - sensor_data: data sensor terbaru
    """

    def __init__(self, camera: CameraManager, sensors: SensorManager, notifier: Notifier):
        self._camera = camera
        self._sensors = sensors
        self._notifier = notifier

        self._model = YOLO(config.MODEL_PATH)
        logger.info(f"✅ Model YOLO dimuat: {config.MODEL_PATH}")

        # State — dilindungi lock karena dibaca thread Flask juga
        self._lock = threading.Lock()
        self._fire_detected = False
        self._sensor_data = SensorData()

        # Counter internal — hanya diakses detection loop, tidak perlu lock
        self._frame_counter = 0
        self._last_alert_time = 0.0

        os.makedirs(config.LOG_DIR, exist_ok=True)

    # ==========================================================
    # PUBLIC — dibaca oleh Flask route /data
    # ==========================================================

    @property
    def fire_detected(self) -> bool:
        with self._lock:
            return self._fire_detected

    @property
    def sensor_data(self) -> SensorData:
        with self._lock:
            return self._sensor_data

    # ==========================================================
    # DETECTION LOOP
    # ==========================================================

    def start(self):
        """Jalankan detection loop di background thread."""
        t = threading.Thread(target=self._loop, daemon=True)
        t.start()
        logger.info("✅ Detection loop dimulai.")

    def _loop(self):
        while True:
            try:
                self._tick()
            except Exception as e:
                logger.error(f"Detection loop error: {e}")
            time.sleep(0.03)  # ~30 iter/detik

    def _tick(self):
        """Satu siklus deteksi."""
        # 1. Ambil frame dari kamera
        frame = self._camera.capture_bgr()
        if frame is None:
            return

        # 2. Jalankan YOLOv8 inference
        results = self._model(frame, verbose=False)
        annotated = results[0].plot()

        # 3. Cek apakah ada fire class dengan confidence cukup
        fire_in_frame = any(
            model_label == config.FIRE_CLASS_NAME and float(conf) > config.FIRE_CONF
            for r in results
            for conf, model_label in zip(r.boxes.conf, [self._model.names[int(c)] for c in r.boxes.cls])
        )

        # 4. Update counter frame berturut-turut
        self._frame_counter = self._frame_counter + 1 if fire_in_frame else 0

        # 5. Baca sensor
        sensor_data = self._sensors.read()

        # 6. Keputusan: visual atau sensor
        visual_fire = self._frame_counter >= config.FIRE_FRAME_MIN
        sensor_fire = sensor_data.is_dangerous
        is_fire = visual_fire or sensor_fire

        # 7. Update state (dilindungi lock)
        with self._lock:
            self._fire_detected = is_fire
            self._sensor_data = sensor_data

        # 8. Overlay info pada frame
        source = "Kamera" if visual_fire else ("Sensor" if sensor_fire else "")
        annotated = self._draw_overlay(annotated, sensor_data, is_fire, source)

        # 9. Kirim frame ke camera buffer (untuk streaming web)
        self._camera.update_frame(annotated)

        # 10. Kirim notifikasi jika perlu
        now = time.time()
        if is_fire and (now - self._last_alert_time > config.ALERT_COOLDOWN):
            self._last_alert_time = now
            filename = os.path.join(config.LOG_DIR, f"fire_{int(now)}.jpg")
            cv2.imwrite(filename, annotated, [cv2.IMWRITE_JPEG_QUALITY, 60])
            self._notifier.send_fire_alert(filename, sensor_data, source)
            logger.warning(
                f"🔥 ALERT | Suhu: {sensor_data.temperature}°C | "
                f"Asap: {sensor_data.smoke} | Sumber: {source}"
            )

    def _draw_overlay(
        self, frame, sensor_data: SensorData, is_fire: bool, source: str
    ):
        """Tambahkan overlay teks info sensor dan status ke frame."""
        color = (0, 0, 255) if is_fire else (0, 200, 0)
        lines = [
            time.strftime("%Y-%m-%d %H:%M:%S"),
            f"Suhu: {sensor_data.temperature:.1f}C  Hum: {sensor_data.humidity:.0f}%",
            f"Asap: {'YA' if sensor_data.smoke else 'TIDAK'}",
        ]
        if is_fire:
            lines.append(f"⚠ FIRE DETECTED — {source}")

        for i, line in enumerate(lines):
            cv2.putText(
                frame, line,
                (10, 25 + i * 28),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6, color, 2, cv2.LINE_AA
            )
        return frame
