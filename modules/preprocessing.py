"""Preprocessing dataset & validasi input laporan (komponen: Kualitas dataset - Decision Making)."""
import pandas as pd

from .geo import check_in_minut, haversine_m

SEVERITY_MAP = {
    "rendah": "Rendah", "low": "Rendah", "r": "Rendah",
    "sedang": "Sedang", "medium": "Sedang", "s": "Sedang",
    "tinggi": "Tinggi", "high": "Tinggi", "t": "Tinggi",
}
STATUS_MAP = {
    "valid": "Valid", "terverifikasi": "Valid", "benar": "Valid",
    "palsu": "Palsu", "hoax": "Palsu", "iseng": "Palsu", "false": "Palsu",
    "belum": "Belum Diverifikasi", "pending": "Belum Diverifikasi",
    "belum diverifikasi": "Belum Diverifikasi",
}
REQUIRED = ["id_laporan", "tanggal", "waktu", "latitude", "longitude",
            "deskripsi_pelapor", "tingkat_keparahan", "status_validasi"]


def clean_dataset(df: pd.DataFrame):
    """Bersihkan dataset historis. Return (df_bersih, df_ditolak, laporan_kualitas)."""
    rep = {"baris_awal": int(len(df)), "langkah": []}
    df = df.copy()
    df.columns = [c.strip().lower() for c in df.columns]
    missing_cols = [c for c in REQUIRED if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Kolom wajib hilang: {missing_cols}")

    rejected = []

    def reject(frame, mask, alasan):
        n = int(mask.sum())
        if n:
            r = frame[mask].copy()
            r["alasan_ditolak"] = alasan
            rejected.append(r)
        rep["langkah"].append({"langkah": alasan, "jumlah": n})
        return frame[~mask]

    # 1. duplikat
    dup = df.duplicated(subset=["tanggal", "waktu", "latitude", "longitude", "deskripsi_pelapor"], keep="first")
    df = reject(df, dup, "Duplikat laporan")

    # 2. koordinat numerik
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = reject(df, df["latitude"].isna() | df["longitude"].isna(), "Koordinat kosong / bukan angka")

    # 3. perbaiki lat/lon tertukar (lat ~124, lon ~1) -> ditukar otomatis
    swapped = (df["latitude"].abs() > 90) & (df["longitude"].abs() <= 90)
    if swapped.any():
        tmp = df.loc[swapped, "latitude"].copy()
        df.loc[swapped, "latitude"] = df.loc[swapped, "longitude"]
        df.loc[swapped, "longitude"] = tmp
    rep["langkah"].append({"langkah": "Koreksi lat/lon tertukar (auto-fix)", "jumlah": int(swapped.sum())})

    # 4. tanggal/waktu valid
    df["timestamp"] = pd.to_datetime(df["tanggal"].astype(str) + " " + df["waktu"].astype(str), errors="coerce")
    df = reject(df, df["timestamp"].isna(), "Tanggal/waktu tidak valid")

    # 5. bounding box + zona pengecualian Minut
    if len(df):
        in_area = df.apply(lambda r: check_in_minut(r["latitude"], r["longitude"])[0], axis=1)
    else:
        in_area = pd.Series([], dtype=bool)
    df = reject(df, ~in_area, "Koordinat di luar wilayah Minahasa Utara (out of bounds)")

    # 6. normalisasi label
    df["tingkat_keparahan"] = df["tingkat_keparahan"].astype(str).str.strip().str.lower().map(SEVERITY_MAP)
    df["status_validasi"] = df["status_validasi"].astype(str).str.strip().str.lower().map(STATUS_MAP)
    df = reject(df, df["tingkat_keparahan"].isna() | df["status_validasi"].isna(),
                "Label keparahan/status tidak dikenali")

    # 7. teks
    df["deskripsi_pelapor"] = (df["deskripsi_pelapor"].astype(str).str.strip()
                               .str.replace(r"\s+", " ", regex=True))
    df = reject(df, df["deskripsi_pelapor"].str.len() < 5, "Deskripsi terlalu pendek (<5 karakter)")

    df = df.sort_values("timestamp").reset_index(drop=True)
    rejected_df = pd.concat(rejected) if rejected else pd.DataFrame()
    rep["baris_bersih"] = int(len(df))
    rep["baris_ditolak"] = int(len(rejected_df))
    rep["persen_lolos"] = round(100 * len(df) / max(rep["baris_awal"], 1), 1)
    return df, rejected_df, rep


def historical_context(df_clean: pd.DataFrame, lat: float, lon: float, radius_m: int = 3000):
    """Konteks historis di sekitar titik laporan (dipakai Explainable AI)."""
    if df_clean is None or df_clean.empty:
        return {"jumlah": 0, "tinggi": 0, "valid": 0, "radius_m": radius_m}
    d = df_clean.apply(lambda r: haversine_m(lat, lon, r["latitude"], r["longitude"]), axis=1)
    near = df_clean[d <= radius_m]
    return {
        "jumlah": int(len(near)),
        "tinggi": int((near["tingkat_keparahan"] == "Tinggi").sum()),
        "valid": int((near["status_validasi"] == "Valid").sum()),
        "radius_m": radius_m,
    }


def validate_report_input(lat_raw, lon_raw):
    """Validasi koordinat laporan baru. Return dict {ok, lat, lon, status, alasan}."""
    try:
        lat, lon = float(lat_raw), float(lon_raw)
    except (TypeError, ValueError):
        return {"ok": False, "status": "KOORDINAT_TIDAK_VALID", "lat": None, "lon": None,
                "alasan": "Koordinat kosong atau bukan angka. Aktifkan izin lokasi (GPS)."}
    if abs(lat) > 90 and abs(lon) <= 90:  # tertukar
        lat, lon = lon, lat
    ok, alasan = check_in_minut(lat, lon)
    if not ok:
        return {"ok": False, "status": "DI_LUAR_WILAYAH", "alasan": alasan, "lat": lat, "lon": lon}
    return {"ok": True, "status": "VALID", "alasan": alasan, "lat": lat, "lon": lon}
