"""
sensors.py
----------
Mengelola semua pembacaan sensor fisik: DHT22 dan MQ2.

Pola yang dipakai:
- Setiap sensor punya class sendiri
- Error sensor tidak crash program utama — dicatat saja
- State sensor dibaca via property, bukan variabel global
"""

import logging
from dataclasses import dataclass

import config

logger = logging.getLogger(__name__)


@dataclass
class SensorData:
    """Snapshot data sensor pada satu waktu tertentu."""
    temperature: float = 0.0
    humidity: float = 0.0
    smoke: bool = False

    @property
    def is_dangerous(self) -> bool:
        """True jika kondisi sensor mengindikasikan bahaya kebakaran."""
        return (self.temperature > config.TEMP_THRESHOLD) and self.smoke


class DHT22Sensor:
    """Wrapper untuk sensor DHT22."""

    def __init__(self):
        self._sensor = None
        self._available = False
        self._init()

    def _init(self):
        try:
            import adafruit_dht
            import board
            pin = getattr(board, f"D{config.DHT_PIN}")
            self._sensor = adafruit_dht.DHT22(pin)
            self._available = True
            logger.info(f"✅ DHT22 siap di GPIO{config.DHT_PIN}")
        except ImportError:
            logger.warning("⚠️  adafruit_dht tidak tersedia — data suhu/kelembaban dinonaktifkan.")
        except Exception as e:
            logger.warning(f"⚠️  DHT22 gagal init: {e}")

    @property
    def is_available(self) -> bool:
        return self._available

    def read(self) -> tuple[float, float]:
        """
        Baca suhu dan kelembaban.
        Return: (temperature, humidity) atau (0.0, 0.0) jika gagal.
        """
        if not self._available or self._sensor is None:
            return 0.0, 0.0
        try:
            temp = self._sensor.temperature
            hum = self._sensor.humidity
            if temp is not None and hum is not None:
                return round(float(temp), 1), round(float(hum), 1)
        except RuntimeError:
            # DHT22 sering error sementara saat baca — normal, abaikan
            pass
        except Exception as e:
            logger.warning(f"DHT22 baca error: {e}")
        return 0.0, 0.0

    def close(self):
        if self._sensor is not None:
            try:
                self._sensor.exit()
            except Exception:
                pass


class MQ2Sensor:
    """Wrapper untuk sensor MQ2 (pin digital output)."""

    def __init__(self):
        self._sensor = None
        self._available = False
        self._init()

    def _init(self):
        try:
            from gpiozero import DigitalInputDevice
            self._sensor = DigitalInputDevice(config.MQ2_PIN)
            self._available = True
            logger.info(f"✅ MQ2 siap di GPIO{config.MQ2_PIN}")
        except ImportError:
            logger.warning("⚠️  gpiozero tidak tersedia — data asap dinonaktifkan.")
        except Exception as e:
            logger.warning(f"⚠️  MQ2 gagal init: {e}")

    @property
    def is_available(self) -> bool:
        return self._available

    def read(self) -> bool:
        """
        Baca status asap.
        Return: True jika asap terdeteksi (LOW pada pin digital MQ2).
        """
        if not self._available or self._sensor is None:
            return False
        try:
            # MQ2 output digital: LOW (0) = asap terdeteksi
            return self._sensor.value == 0
        except Exception as e:
            logger.warning(f"MQ2 baca error: {e}")
            return False

    def close(self):
        if self._sensor is not None:
            try:
                self._sensor.close()
            except Exception:
                pass


class SensorManager:
    """
    Menggabungkan semua sensor dan menghasilkan satu SensorData.
    Ini yang dipanggil oleh detector.py.
    """

    def __init__(self):
        self.dht = DHT22Sensor()
        self.mq2 = MQ2Sensor()

    def read(self) -> SensorData:
        """Baca semua sensor dan return SensorData snapshot."""
        temp, hum = self.dht.read()
        smoke = self.mq2.read()
        return SensorData(temperature=temp, humidity=hum, smoke=smoke)

    @property
    def status(self) -> dict:
        """Status ketersediaan sensor — untuk startup message."""
        return {
            "dht22": self.dht.is_available,
            "mq2": self.mq2.is_available,
        }

    def close(self):
        """Cleanup semua sensor — dipanggil saat program tutup."""
        self.dht.close()
        self.mq2.close()
        logger.info("✅ Sensor cleanup selesai.")
