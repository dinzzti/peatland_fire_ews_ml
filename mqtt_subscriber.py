"""Menerima data ESP32 dari broker HiveMQ, hitung confidence dari .pkl, lalu menambahkannya ke CSV."""

import csv
import json
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
import paho.mqtt.client as mqtt

BROKER = "broker.hivemq.com"
PORT = 1883
TOPIC = "peatguard/kenapanyak/dht11"  # harus sama persis dengan topik di ESP32

BASE = Path(__file__).resolve().parent
CSV_PATH = BASE / "data" / "data_monitoring.csv"
MODEL_PATH = BASE / "models" / "model_dht11_sintetis.pkl"

KOLOM = [
    "timestamp",
    "device_id",
    "temperature",
    "humidity",
    "prediction",
    "confidence",
]
KELAS = {
    "0": "Normal",
    "1": "Waspada",
    "2": "Siaga",
    "normal": "Normal",
    "waspada": "Waspada",
    "siaga": "Siaga",
}
URUTAN_KELAS = ["Normal", "Waspada", "Siaga"]

isi_model = joblib.load(MODEL_PATH)
MODEL = isi_model["model"] if isinstance(isi_model, dict) else isi_model


def hitung_confidence(suhu, lembap, pred_label):
    X = pd.DataFrame({"suhu": [int(round(suhu))], "lembap": [int(round(lembap))]})
    proba = MODEL.predict_proba(X)[0]
    kode_kelas = URUTAN_KELAS.index(pred_label)
    daftar_kelas = list(MODEL.classes_)
    idx = (
        daftar_kelas.index(kode_kelas)
        if kode_kelas in daftar_kelas
        else int(proba.argmax())
    )
    return f"{proba[idx]:.1%}"


def saat_terhubung(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print("Gagal terhubung:", reason_code)
        return
    client.subscribe(TOPIC)
    print(f"Terhubung. Menunggu data di topik {TOPIC}")


def saat_pesan(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        suhu = float(data["temperature"])
        lembap = float(data["humidity"])
        pred_label = KELAS[str(data["prediction"]).strip().lower()]
        conf = data.get("confidence", "")
        if conf == "" or conf is None:
            conf = hitung_confidence(suhu, lembap, pred_label)

        baris = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),  # waktu diterima
            "device_id": data.get("device_id", "ESP32_01"),
            "temperature": suhu,
            "humidity": lembap,
            "prediction": pred_label,
            "confidence": conf,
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
    client.loop_forever()  # otomatis menyambung ulang jika koneksi putus
