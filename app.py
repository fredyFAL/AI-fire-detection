"""
app.py
------
Flask web server — hanya menangani routing HTTP.
Tidak ada logic deteksi atau sensor di sini.

Route:
  GET /         → halaman monitoring (index.html)
  GET /video    → MJPEG stream
  GET /data     → JSON status sistem (untuk polling dari dashboard)
"""

from flask import Flask, Response, render_template, jsonify

from camera import CameraManager
from detector import FireDetector

flask_app = Flask(__name__)

# Diisi oleh main.py setelah semua komponen siap
_camera: CameraManager | None = None
_detector: FireDetector | None = None


def init_app(camera: CameraManager, detector: FireDetector):
    """
    Daftarkan dependensi ke Flask app.
    Dipanggil dari main.py sebelum server dijalankan.
    """
    global _camera, _detector
    _camera = camera
    _detector = detector


@flask_app.route("/")
def index():
    return render_template("index.html")


@flask_app.route("/video")
def video():
    return Response(
        _camera.generate_jpeg_stream(),
        mimetype="multipart/x-mixed-replace; boundary=frame"
    )


@flask_app.route("/data")
def data():
    """
    JSON endpoint untuk dashboard polling.
    Contoh response:
    {
      "fire": false,
      "temperature": 28.5,
      "humidity": 65.0,
      "smoke": false
    }
    """
    sensor = _detector.sensor_data
    return jsonify({
        "fire": _detector.fire_detected,
        "temperature": sensor.temperature,
        "humidity": sensor.humidity,
        "smoke": sensor.smoke,
    })
