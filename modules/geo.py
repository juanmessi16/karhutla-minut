"""Utilitas geospasial: validasi wilayah Kabupaten Minahasa Utara (Minut).

CATATAN: batas wilayah di sini adalah APROKSIMASI (bounding box + zona
pengecualian Kota Manado & Kota Bitung). Untuk produksi, ganti dengan poligon
GeoJSON resmi batas administrasi (BIG/BPS) dan gunakan point-in-polygon.
"""
from math import radians, sin, cos, asin, sqrt

# Bounding box kasar Kab. Minahasa Utara
MINUT_BBOX = {"lat_min": 1.34, "lat_max": 1.90, "lon_min": 124.75, "lon_max": 125.25}

# Enclave kota yang berada di dalam bbox tapi BUKAN wilayah Minut
EXCLUSION_ZONES = [
    {"nama": "Kota Manado", "lat": 1.4930, "lon": 124.8413, "radius_m": 9000},
    {"nama": "Kota Bitung", "lat": 1.4404, "lon": 125.1824, "radius_m": 8000},
]

# Titik acuan (koordinat perkiraan) untuk analisis kedekatan pemukiman / lokasi
LANDMARKS = [
    {"nama": "Airmadidi", "kecamatan": "Airmadidi", "lat": 1.4150, "lon": 124.9870, "tipe": "pemukiman"},
    {"nama": "Kalawat", "kecamatan": "Kalawat", "lat": 1.4764, "lon": 124.9970, "tipe": "pemukiman"},
    {"nama": "Dimembe", "kecamatan": "Dimembe", "lat": 1.5200, "lon": 124.9300, "tipe": "pemukiman"},
    {"nama": "Talawaan", "kecamatan": "Talawaan", "lat": 1.4700, "lon": 124.9500, "tipe": "pemukiman"},
    {"nama": "Kauditan", "kecamatan": "Kauditan", "lat": 1.5800, "lon": 124.9800, "tipe": "pemukiman"},
    {"nama": "Wori", "kecamatan": "Wori", "lat": 1.6000, "lon": 124.8000, "tipe": "pemukiman"},
    {"nama": "Kema", "kecamatan": "Kema", "lat": 1.3700, "lon": 125.0600, "tipe": "pemukiman"},
    {"nama": "Likupang", "kecamatan": "Likupang", "lat": 1.6700, "lon": 125.0400, "tipe": "pemukiman"},
    {"nama": "Lereng Gunung Klabat", "kecamatan": "Airmadidi", "lat": 1.4667, "lon": 125.0333, "tipe": "hutan"},
]

# Pos pemadam acuan (perkiraan; sesuaikan dengan data resmi Damkar Minut)
POS_DAMKAR = {"nama": "Pos Damkar Minahasa Utara (Airmadidi)", "lat": 1.4150, "lon": 124.9870}


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    """Jarak great-circle dalam meter."""
    R = 6371000.0
    p1, p2 = radians(lat1), radians(lat2)
    dphi = p2 - p1
    dl = radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * R * asin(sqrt(a))


def check_in_minut(lat: float, lon: float):
    """Return (ok: bool, alasan: str)."""
    b = MINUT_BBOX
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return False, "Koordinat tidak valid secara geografis"
    if not (b["lat_min"] <= lat <= b["lat_max"] and b["lon_min"] <= lon <= b["lon_max"]):
        return False, "Di luar bounding box Kabupaten Minahasa Utara"
    for z in EXCLUSION_ZONES:
        if haversine_m(lat, lon, z["lat"], z["lon"]) <= z["radius_m"]:
            return False, f"Berada di wilayah {z['nama']} (bukan wilayah operasi Damkar Minut)"
    return True, "Di dalam wilayah Minahasa Utara"


def nearest_landmark(lat: float, lon: float):
    best = min(LANDMARKS, key=lambda p: haversine_m(lat, lon, p["lat"], p["lon"]))
    return best, haversine_m(lat, lon, best["lat"], best["lon"])


def nearest_settlement(lat: float, lon: float):
    cands = [p for p in LANDMARKS if p["tipe"] == "pemukiman"]
    best = min(cands, key=lambda p: haversine_m(lat, lon, p["lat"], p["lon"]))
    return best, haversine_m(lat, lon, best["lat"], best["lon"])
