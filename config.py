"""
config.py
---------
Semua konfigurasi sistem dibaca dari file .env.
Jangan pernah hardcode token/API key di sini.
"""

import os
from dotenv import load_dotenv

load_dotenv()  # baca file .env di root folder proyek

# ======================
# TELEGRAM
# ======================
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# ======================
# WHATSAPP (Meta Cloud API)
# ======================
WA_ACCESS_TOKEN = os.getenv("WA_ACCESS_TOKEN", "")
WA_PHONE_NUMBER_ID = os.getenv("WA_PHONE_NUMBER_ID", "")
WA_TARGET_NUMBER = os.getenv("WA_TARGET_NUMBER", "")  # format: 628xxxxxxxx

# ======================
# MODEL AI
# ======================
MODEL_PATH = os.getenv("MODEL_PATH", "epochs200.pt")
FIRE_CLASS_NAME = "Fire"          # nama class di model kamu
FIRE_CONF = float(os.getenv("FIRE_CONF", "0.8"))          # minimum confidence
FIRE_FRAME_MIN = int(os.getenv("FIRE_FRAME_MIN", "5"))    # frame berturut-turut sebelum alert

# ======================
# SENSOR
# ======================
DHT_PIN = int(os.getenv("DHT_PIN", "4"))           # GPIO pin DHT22
MQ2_PIN = int(os.getenv("MQ2_PIN", "17"))          # GPIO pin MQ2 digital output
TEMP_THRESHOLD = float(os.getenv("TEMP_THRESHOLD", "40.0"))  # suhu berbahaya (°C)

# ======================
# KAMERA
# ======================
CAM_WIDTH = int(os.getenv("CAM_WIDTH", "640"))
CAM_HEIGHT = int(os.getenv("CAM_HEIGHT", "480"))

# ======================
# SISTEM
# ======================
ALERT_COOLDOWN = int(os.getenv("ALERT_COOLDOWN", "20"))   # jeda antar notifikasi (detik)
USE_NGROK = os.getenv("USE_NGROK", "true").lower() == "true"
LOG_DIR = os.getenv("LOG_DIR", "logs")
FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
