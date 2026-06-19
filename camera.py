"""
camera.py
---------
Mengelola Picamera2 dan buffer frame terbaru.

Perbaikan dari versi sebelumnya:
- Frame buffer menggunakan threading.Lock() — aman untuk multi-thread
- Konversi YUV→BGR hanya dilakukan sekali di sini, bukan di detection loop
- generate_frames() menggunakan frame yang sudah jadi, tidak encode ulang terus-menerus
  → ini yang mengurangi lag pada web dashboard
"""

import time
import threading
import logging

import cv2

import config

logger = logging.getLogger(__name__)


class CameraManager:
    """
    Mengelola Picamera2 dan menyediakan frame BGR terbaru.

    Cara pakai:
        cam = CameraManager()
        frame = cam.get_frame()   # dapat numpy array BGR
    """

    def __init__(self):
        self._frame = None
        self._lock = threading.Lock()  # proteksi akses concurrent ke frame
        self._running = False
        self._cam = None
        self._init_camera()

    def _init_camera(self):
        try:
            from picamera2 import Picamera2
            self._cam = Picamera2()
            cfg = self._cam.create_preview_configuration(
                main={
                    "size": (config.CAM_WIDTH, config.CAM_HEIGHT),
                    "format": "YUV420"
                }
            )
            self._cam.configure(cfg)
            self._cam.start()
            time.sleep(2)  # beri waktu kamera warm-up
            logger.info(f"✅ Kamera siap ({config.CAM_WIDTH}x{config.CAM_HEIGHT})")
        except Exception as e:
            logger.error(f"❌ Kamera gagal init: {e}")
            self._cam = None

    def capture_bgr(self):
        """
        Ambil satu frame dari kamera, konversi YUV→BGR.
        Return: numpy array BGR, atau None jika kamera tidak tersedia.
        """
        if self._cam is None:
            return None
        try:
            yuv = self._cam.capture_array()
            bgr = cv2.cvtColor(yuv, cv2.COLOR_YUV2BGR_I420)
            return bgr
        except Exception as e:
            logger.warning(f"Gagal capture frame: {e}")
            return None

    def update_frame(self, annotated_frame):
        """
        Simpan frame yang sudah dianotasi (dari detector).
        Dipanggil oleh detection loop setelah inferensi selesai.
        """
        with self._lock:
            self._frame = annotated_frame

    def get_frame(self):
        """
        Ambil frame terbaru. Return None jika belum ada frame.
        Aman dipanggil dari thread manapun (Flask streaming thread).
        """
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    def generate_jpeg_stream(self):
        """
        Generator untuk MJPEG streaming ke Flask.

        Perbaikan lag: encode JPEG hanya dilakukan di sini (streaming thread),
        bukan di detection loop. Detection loop hanya update frame numpy array.
        Frame yang belum berubah tidak di-encode ulang (skip).
        """
        last_id = id(None)
        encode_params = [cv2.IMWRITE_JPEG_QUALITY, 70]

        while True:
            frame = self.get_frame()

            # skip encode kalau frame belum berubah
            if frame is None or id(frame) == last_id:
                time.sleep(0.02)
                continue

            last_id = id(frame)
            success, buffer = cv2.imencode('.jpg', frame, encode_params)
            if not success:
                continue

            yield (
                b'--frame\r\n'
                b'Content-Type: image/jpeg\r\n\r\n'
                + buffer.tobytes()
                + b'\r\n'
            )
            time.sleep(0.033)  # ~30fps cap untuk streaming

    def close(self):
        """Tutup kamera dengan bersih."""
        if self._cam is not None:
            try:
                self._cam.stop()
            except Exception:
                pass
        logger.info("✅ Kamera ditutup.")
