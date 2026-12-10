import time
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import streamlit as st
from sklearn.base import clone
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict

BASE = Path(__file__).resolve().parent
MODEL_PATH = BASE / "models" / "model_dht11_sintetis.pkl"
DATASET_PATH = BASE / "data" / "data_dht11" / "dataset_dummy_dht11.csv"
LIVE_PATH = BASE / "data" / "data_monitoring.csv"

KELAS = ["Normal", "Waspada", "Siaga"]
WARNA = {"Normal": "#237a57", "Waspada": "#a66b00", "Siaga": "#b33b36"}
LED = {"Normal": "#2fae73", "Waspada": "#f0b323", "Siaga": "#e0453e"}

st.set_page_config(page_title="Monitoring Risiko Kebakaran Lahan", page_icon="🌿", layout="wide")
st.markdown("""
<style>
.stApp {background:#f4f7f9;}
[data-testid="stHeader"] {background:rgba(0,0,0,0);}
.dashboard-header {background:#123b46; padding:1.35rem 1.6rem; border-radius:13px; margin-bottom:1.1rem;}
.dashboard-header h1 {color:white; font-size:1.65rem; margin:0; padding:0 0 .35rem 0;}
.dashboard-header p {color:#d9e8eb; margin:0; font-size:.95rem;}
.metric-card {background:white; border:1px solid #e1e8ec; border-radius:12px; padding:1rem 1.1rem; min-height:128px; margin-bottom:.6rem;}
.metric-label {color:#647782; font-size:.85rem; margin-bottom:.45rem;}
.metric-value {color:#173d49; font-size:1.8rem; font-weight:700;}
.metric-unit {color:#71818a; font-size:.85rem; margin-left:.25rem;}
.led {display:inline-block; width:16px; height:16px; border-radius:50%; margin-right:8px;}
.note {color:#52656e; background:#eaf1f4; border-left:4px solid #547d89; padding:.75rem .9rem; border-radius:5px; font-size:.88rem; margin-bottom:1rem;}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def muat_model():
    isi = joblib.load(MODEL_PATH)
    return isi["model"] if isinstance(isi, dict) else isi


@st.cache_data
def muat_dataset():
    d = pd.read_csv(DATASET_PATH).sort_values("Timestamp_ms").reset_index(drop=True)
    d["Label"] = d["Label"].str.strip().str.capitalize()
    return d


def fitur(suhu, lembap):
    # DHT11 dan ambang pohon di ESP32 memakai bilangan bulat
    return pd.DataFrame({"suhu": pd.Series(suhu).round().astype(int),
                         "lembap": pd.Series(lembap).round().astype(int)})


@st.cache_data
def evaluasi():
    """Mengulang evaluasi notebook: buang duplikat, 5-fold stratified."""
    d = pd.read_csv(DATASET_PATH)   # urutan asli, sama seperti di notebook
    d["Label"] = d["Label"].str.strip().str.capitalize()
    X = fitur(d["Suhu_C"], d["Kelembapan_Persen"])
    X["label"] = d["Label"].map({k: i for i, k in enumerate(KELAS)})
    X = X.drop_duplicates().reset_index(drop=True)
    y = X.pop("label")
    pred = cross_val_predict(clone(muat_model()), X, y,
                             cv=StratifiedKFold(5, shuffle=True, random_state=42))
    laporan = classification_report(y, pred, labels=[0, 1, 2], target_names=KELAS,
                                    output_dict=True, zero_division=0)
    return accuracy_score(y, pred), laporan, confusion_matrix(y, pred, labels=[0, 1, 2]), len(X)


def kartu(kolom, judul, nilai, unit="", warna="#173d49", bawah=""):
    kolom.markdown(
        f'<div class="metric-card"><div class="metric-label">{judul}</div>'
        f'<div class="metric-value" style="color:{warna}">{nilai}<span class="metric-unit">{unit}</span></div>'
        f'<div class="metric-label">{bawah}</div></div>', unsafe_allow_html=True)


def kondisi(suhu, lembap, status, ket):
    a, b, c, d = st.columns(4)
    kartu(a, "Suhu udara", f"{suhu:.1f}", "°C")
    kartu(b, "Kelembapan udara", f"{lembap:.1f}", "%")
    kartu(c, "Status klasifikasi", status, warna=WARNA[status], bawah=ket)
    lampu = "".join(f'<span class="led" style="background:{LED[k] if k == status else "#d5dde1"}"></span>'
                    for k in KELAS)
    d.markdown(f'<div class="metric-card"><div class="metric-label">Indikator LED</div>'
               f'<div style="padding:.6rem 0">{lampu}</div>'
               f'<div class="metric-label">Hijau, kuning, merah</div></div>', unsafe_allow_html=True)


def grafik(d, x):
    kiri, kanan = st.columns(2)
    for kol, y, judul, warna in [(kiri, "suhu", "Perubahan suhu udara (°C)", "#c4622d"),
                                 (kanan, "lembap", "Perubahan kelembapan udara (%)", "#2b7a9b")]:
        fig = px.line(d, x=x, y=y, markers=True, title=judul, labels={x: "Waktu", y: ""})
        fig.update_traces(line_color=warna, marker_size=5)
        fig.update_layout(height=320, margin=dict(l=15, r=15, t=55, b=15),
                          paper_bgcolor="white", plot_bgcolor="white")
        fig.update_yaxes(gridcolor="#edf1f3")
        kol.plotly_chart(fig, width="stretch")


def riwayat(d):
    st.subheader("Riwayat pengamatan")
    st.dataframe(d.iloc[::-1], width="stretch", hide_index=True)


@st.fragment(run_every=5)
def tampilan_live(batas_menit):
    try:
        d = pd.read_csv(LIVE_PATH, parse_dates=["timestamp"])
    except (FileNotFoundError, pd.errors.EmptyDataError):
        d = pd.DataFrame()
    if d.empty:
        st.info("Belum ada data dari ESP32. Jalankan `python mqtt_subscriber.py`, "
                "lalu nyalakan ESP32 dengan topik MQTT yang sama.")
        return
    akhir = d.iloc[-1]
    umur = (datetime.now() - akhir["timestamp"]).total_seconds() / 60
    pesan = f"Pesan terakhir diterima {akhir['timestamp']:%d-%m-%Y %H:%M:%S} dari {akhir['device_id']}."
    if umur <= batas_menit:
        st.success(pesan)
    else:
        st.warning(f"{pesan} Sudah lebih dari {batas_menit} menit tidak ada data baru.")
    kondisi(akhir["temperature"], akhir["humidity"], akhir["prediction"], "Prediksi dari ESP32")
    d = d.rename(columns={"temperature": "suhu", "humidity": "lembap"})
    grafik(d.tail(200), "timestamp")
    riwayat(d.tail(20).rename(columns={"timestamp": "Waktu", "device_id": "Perangkat",
                                       "suhu": "Suhu (°C)", "lembap": "Kelembapan (%)",
                                       "prediction": "Prediksi", "confidence": "Confidence"}))


def geser(langkah, total):
    st.session_state.indeks = max(0, min(st.session_state.indeks + langkah, total - 1))


def tampilan_simulasi():
    d = muat_dataset()
    total = len(d)
    st.session_state.setdefault("indeks", 0)
    if st.session_state.pop("maju", False):   # harus sebelum slider dibuat
        geser(1, total)
    st.markdown('<div class="note"><b>Mode simulasi.</b> Data berasal dari dataset sintetis, '
                'bukan pembacaan sensor. Status dihitung oleh model Decision Tree (.pkl).</div>',
                unsafe_allow_html=True)
    a, b, c = st.columns([1, 2, 1])
    a.button("Data sebelumnya", on_click=geser, args=(-1, total), width="stretch")
    putar = b.toggle("Putar otomatis")
    c.button("Data berikutnya", on_click=geser, args=(1, total), width="stretch")
    st.slider("Urutan pengamatan", 0, total - 1, key="indeks")

    h = d.iloc[: st.session_state.indeks + 1].copy()
    pred = muat_model().predict(fitur(h["Suhu_C"], h["Kelembapan_Persen"]))
    h["Prediksi"] = [KELAS[int(p)] for p in pred]
    h["suhu"], h["lembap"] = h["Suhu_C"].round(1), h["Kelembapan_Persen"].round(1)
    h["Waktu"] = pd.to_datetime(h["Timestamp_ms"], unit="ms").dt.strftime("%H:%M:%S")
    akhir = h.iloc[-1]
    kondisi(akhir["suhu"], akhir["lembap"], akhir["Prediksi"], f"Label dataset: {akhir['Label']}")
    grafik(h, "Waktu")
    riwayat(h.tail(10)[["Waktu", "suhu", "lembap", "Prediksi", "Label"]].rename(
        columns={"suhu": "Suhu (°C)", "lembap": "Kelembapan (%)", "Label": "Label dataset"}))
    if putar and st.session_state.indeks < total - 1:
        st.session_state.lanjut = True


def tampilan_model():
    akurasi, lap, cm, n = evaluasi()
    st.markdown(f'<div class="note">Evaluasi 5-fold pada {n} baris unik <b>data sintetis</b>. '
                'Skor ini bukan kemampuan model pada kondisi lapangan.</div>', unsafe_allow_html=True)
    rata = lap["macro avg"]
    for kol, judul, nilai in zip(st.columns(4), ["Accuracy", "Precision (macro)", "Recall (macro)", "F1-score (macro)"],
                                 [akurasi, rata["precision"], rata["recall"], rata["f1-score"]]):
        kartu(kol, judul, f"{nilai:.1%}")
    kiri, kanan = st.columns(2)
    fig = px.imshow(cm, x=KELAS, y=KELAS, text_auto=True, color_continuous_scale="Teal",
                    title="Confusion matrix", labels=dict(x="Prediksi", y="Sebenarnya"))
    fig.update_layout(coloraxis_showscale=False, paper_bgcolor="white", height=360)
    kiri.plotly_chart(fig, width="stretch")
    tabel = pd.DataFrame(lap).T.loc[KELAS, ["precision", "recall", "f1-score", "support"]]
    kanan.markdown("**Hasil per kelas**")
    kanan.dataframe(tabel.round(3), width="stretch")

    st.subheader("Coba model")
    a, b = st.columns(2)
    suhu = a.slider("Suhu (°C)", 20, 45, 30)
    lembap = b.slider("Kelembapan (%)", 20, 95, 60)
    status = KELAS[int(muat_model().predict(fitur([suhu], [lembap]))[0])]
    kondisi(suhu, lembap, status, "Prediksi model .pkl")


st.markdown('<div class="dashboard-header"><h1>Monitoring Risiko Kebakaran Lahan</h1>'
            '<p>IoT-Based Land Fire Risk Monitoring and Early Warning System with Embedded Machine Learning</p></div>',
            unsafe_allow_html=True)
with st.sidebar:
    st.header("Pengaturan")
    mode = st.radio("Sumber data", ["Simulasi CSV", "Live MQTT"])
    batas = st.number_input("Batas data dianggap lama (menit)", 1, 120, 16)

if not MODEL_PATH.exists() or not DATASET_PATH.exists():
    st.error("File model atau dataset tidak ditemukan. Periksa folder models/ dan data/data_dht11/.")
    st.stop()

pantau, model_tab = st.tabs(["Pemantauan", "Evaluasi model"])
st.session_state.lanjut = False
with pantau:
    if mode == "Live MQTT":
        tampilan_live(batas)
    else:
        tampilan_simulasi()
with model_tab:
    tampilan_model()

# putar otomatis: dijalankan setelah seluruh halaman selesai digambar
if st.session_state.lanjut:
    time.sleep(1)
    st.session_state.maju = True
    st.rerun()
