"""Menerima data ESP32 dari broker HiveMQ lalu menambahkannya ke CSV."""
import csv
import json
from datetime import datetime
from pathlib import Path

import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORT = 1883
TOPIC = "peatguard/kenapanyak/dht11"   # harus sama persis dengan topik di ESP32
CSV_PATH = Path(__file__).resolve().parent / "data" / "data_monitoring.csv"
KOLOM = ["timestamp", "device_id", "temperature", "humidity", "prediction", "confidence"]
KELAS = {"0": "Normal", "1": "Waspada", "2": "Siaga",
         "normal": "Normal", "waspada": "Waspada", "siaga": "Siaga"}


def saat_terhubung(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print("Gagal terhubung:", reason_code)
        return
    client.subscribe(TOPIC)
    print(f"Terhubung. Menunggu data di topik {TOPIC}")


def saat_pesan(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        baris = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),  # waktu diterima
            "device_id": data.get("device_id", "ESP32_01"),
            "temperature": float(data["temperature"]),
            "humidity": float(data["humidity"]),
            "prediction": KELAS[str(data["prediction"]).strip().lower()],
            "confidence": data.get("confidence", ""),
        }
    except (ValueError, KeyError, TypeError, AttributeError) as err:
        print("Pesan diabaikan:", msg.payload, "|", repr(err))
        return
    baru = not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0
    with CSV_PATH.open("a", newline="", encoding="utf-8") as f:
        penulis = csv.DictWriter(f, fieldnames=KOLOM)
        if baru:
            penulis.writeheader()
        penulis.writerow(baris)
    print("Tersimpan:", baris)


if __name__ == "__main__":
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = saat_terhubung
    client.on_message = saat_pesan
    client.connect(BROKER, PORT, keepalive=60)
    client.loop_forever()   # otomatis menyambung ulang jika koneksi putus
