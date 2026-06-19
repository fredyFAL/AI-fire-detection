"""
main.py
-------
Entry point sistem fire detection.

Tanggung jawab:
- Setup logging
- Inisialisasi semua komponen (camera, sensor, detector, notifier)
- Jalankan detection loop
- Jalankan Flask server
- Cleanup saat keluar

Tidak ada logic deteksi atau sensor di sini.
"""

import atexit
import logging
import os
import sys

import config
from camera import CameraManager
from sensors import SensorManager
from notifier import Notifier
from detector import FireDetector
from app import flask_app, init_app

# ======================
# SETUP LOGGING
# ======================
os.makedirs(config.LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(os.path.join(config.LOG_DIR, "system.log")),
    ]
)
logger = logging.getLogger(__name__)


# ======================
# INISIALISASI KOMPONEN
# ======================

logger.info("=== Fire Detection System Starting ===")

camera = CameraManager()
sensors = SensorManager()
notifier = Notifier()
detector = FireDetector(camera, sensors, notifier)

init_app(camera, detector)


# ======================
# CLEANUP
# ======================

def on_exit():
    logger.info("Shutdown — cleanup dimulai...")
    camera.close()
    sensors.close()
    logger.info("=== Sistem dimatikan dengan bersih ===")

atexit.register(on_exit)


# ======================
# STARTUP
# ======================

if __name__ == "__main__":
    # Mulai detection loop di background thread
    detector.start()

    # Setup ngrok kalau aktif
    if config.USE_NGROK:
        try:
            from pyngrok import ngrok
            public_url = ngrok.connect(config.FLASK_PORT).public_url
            notifier.set_public_url(public_url)
            logger.info(f"🌐 NGROK URL: {public_url}")
        except Exception as e:
            logger.warning(f"Ngrok gagal: {e}")

    # Kirim pesan startup
    notifier.send_startup_message(sensors.status)

    # Jalankan Flask (blocking)
    logger.info(f"Flask berjalan di port {config.FLASK_PORT}")
    flask_app.run(
        host="0.0.0.0",
        port=config.FLASK_PORT,
        debug=False,
        threaded=True   # penting: izinkan Flask handle request dari thread berbeda
    )
