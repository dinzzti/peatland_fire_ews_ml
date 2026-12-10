# Dashboard Monitoring Risiko Kebakaran Lahan

## Menjalankan (buka terminal di folder ini)
    python -m venv .venv
    .venv\Scripts\activate            # Windows (Mac/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    streamlit run app.py

Mode "Simulasi CSV" langsung jalan tanpa ESP32.

## Mode Live MQTT
1. Terminal kedua: `python mqtt_subscriber.py`
2. ESP32 mengirim ke broker.hivemq.com port 1883, topik `peatguard/kenapanyak/dht11`
3. Di sidebar dashboard pilih "Live MQTT"

Contoh pesan:

    {"device_id": "ESP32_01", "temperature": 32.5, "humidity": 65.0, "prediction": "Waspada"}

`prediction` boleh berupa teks atau angka 0, 1, 2. Waktu dicatat saat pesan diterima.
Broker publik bisa dibaca siapa saja, jadi jangan kirim data rahasia.

## Visualisasi (laporan subbab 3.12.3)
- Suhu dan kelembapan terbaru
- Status Normal / Waspada / Siaga dan indikator LED
- Grafik historis suhu dan kelembapan
- Tabel riwayat pengamatan
- Waktu pesan terakhir diterima (mode Live)
- Accuracy, precision, recall, F1, confusion matrix (subbab 3.8)

## Catatan
- Model dan `dataset_dummy_dht11.csv` adalah data sintetis, bukan rekaman sensor.
- `dataset_dht11_versi_lain_tidak_dipakai.csv` bukan data latih model ini.
- AI Assistant (opsional di laporan) belum dibuat.
