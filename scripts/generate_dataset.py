"""Membuat dataset_karhutla.csv (DATA DUMMY historis, sengaja disisipi data kotor
untuk didemokan pada tahap preprocessing). Jalankan: python scripts/generate_dataset.py"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

random.seed(42)
OUT = Path(__file__).resolve().parent.parent / "data" / "dataset_karhutla.csv"

AREAS = [  # (nama, lat, lon, jitter)
    ("Airmadidi", 1.4150, 124.9870, 0.03), ("Kalawat", 1.4764, 124.9970, 0.03),
    ("Dimembe", 1.5200, 124.9300, 0.03), ("Talawaan", 1.4700, 124.9500, 0.02),
    ("Kauditan", 1.5800, 124.9800, 0.03), ("Wori", 1.6000, 124.8000, 0.03),
    ("Kema", 1.3700, 125.0600, 0.02), ("Likupang", 1.6700, 125.0400, 0.04),
    ("Lereng Klabat", 1.4667, 125.0333, 0.03),
]
DESK = {
    "Tinggi": ["Api besar membakar semak dan pohon, asap hitam tebal, angin kencang",
               "Kebakaran lahan meluas mendekati rumah warga, asap pekat",
               "Api menjalar cepat di kebun kelapa, tidak bisa dipadamkan warga"],
    "Sedang": ["Api di semak belukar, asap putih cukup banyak",
               "Pembakaran lahan kebun mulai meluas ke pinggir hutan",
               "Terlihat api di lereng bukit, asap sedang"],
    "Rendah": ["Warga membakar sampah kebun, api kecil terkendali",
               "Asap tipis dari pembersihan lahan, api kecil",
               "Api unggun kecil di pinggir kebun"],
}
rows, start = [], datetime(2025, 7, 1)
for i in range(1, 121):
    nama, la, lo, j = random.choice(AREAS)
    sev = random.choices(["Rendah", "Sedang", "Tinggi"], [0.4, 0.35, 0.25])[0]
    t = start + timedelta(days=random.randint(0, 120), minutes=random.randint(0, 1439))
    status = random.choices(["Valid", "Palsu", "Belum Diverifikasi"], [0.75, 0.1, 0.15])[0]
    rows.append([f"LP-{i:04d}", t.strftime("%Y-%m-%d"), t.strftime("%H:%M:%S"),
                 round(la + random.uniform(-j, j), 6), round(lo + random.uniform(-j, j), 6),
                 nama, random.choice(DESK[sev]), sev, status])

# --- data kotor yang sengaja disisipkan ---
rows.append(["LP-9001", "2025-09-10", "14:20:00", 1.4930, 124.8413, "Manado", "Api di lahan kosong dekat pasar", "Sedang", "Valid"])
rows.append(["LP-9002", "2025-09-11", "09:05:00", 1.4404, 125.1824, "Bitung", "Kebakaran semak dekat pelabuhan", "Tinggi", "Valid"])
rows.append(["LP-9003", "2025-09-12", "11:00:00", -6.2088, 106.8456, "Jakarta", "Kebakaran gedung", "Tinggi", "Valid"])
rows.append(["LP-9004", "2025-09-13", "10:00:00", "", "", "?", "Ada asap di sana", "Rendah", "Belum"])
rows.append(["LP-9005", "2025-09-14", "16:45:00", 124.9870, 1.4150, "Airmadidi", "Api di semak, lat lon tertukar", "sedang", "valid"])
rows.append(["LP-9006", "tanggal-rusak", "99:99", 1.45, 125.0, "Klabat", "Api besar di lereng", "TINGGI", "Valid"])
rows.append(["LP-9007", "2025-09-15", "12:00:00", 1.47, 124.99, "Kalawat", "ok", "Rendah", "Valid"])
rows.append(["LP-9008", "2025-09-16", "08:30:00", 1.47, 124.99, "Kalawat", "Api kecil sampah kebun", "Mid", "Valid"])
rows.append(rows[5][:])   # duplikat
rows.append(rows[10][:])  # duplikat
random.shuffle(rows)

OUT.parent.mkdir(exist_ok=True)
with open(OUT, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id_laporan", "tanggal", "waktu", "latitude", "longitude", "kecamatan",
                "deskripsi_pelapor", "tingkat_keparahan", "status_validasi"])
    w.writerows(rows)
print(f"Dataset dibuat: {OUT} ({len(rows)} baris)")
