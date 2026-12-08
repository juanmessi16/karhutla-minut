"""Mesin pengambilan keputusan + Explainable AI + Rekomendasi institusi.

Alur: [validasi wilayah] -> [analisis LLM] -> [aturan keputusan] -> [XAI] -> [rekomendasi] -> [notifikasi]
LLM hanya memberi PENILAIAN; keputusan akhir diambil oleh aturan deterministik di sini
sehingga dapat diaudit dan tidak bisa dimanipulasi lewat teks laporan.
"""
from datetime import datetime

from config import Config
from .geo import POS_DAMKAR, haversine_m

LEVELS = ["Rendah", "Sedang", "Tinggi"]

STATUS_LABEL = {
    "ALERT_MERAH": "ALERT MERAH – Kirim Armada",
    "ALERT_KUNING": "ALERT KUNING – Verifikasi Cepat",
    "MONITOR": "Pantau (Risiko Rendah)",
    "TINJAU_MANUAL": "Tinjau Manual Operator",
    "DITOLAK_AI": "Ditolak (Bukan Karhutla)",
    "DI_LUAR_WILAYAH": "Ditolak (Di Luar Wilayah Minut)",
    "KOORDINAT_TIDAK_VALID": "Ditolak (Koordinat Tidak Valid)",
}


def is_dry_season(dt: datetime) -> bool:
    """Asumsi sederhana: musim kemarau Sulut ± Juni–Oktober (ganti dgn data BMKG bila ada)."""
    return 6 <= dt.month <= 10


def decide(llm: dict, ctx: dict) -> dict:
    """ctx: nearest_place, nearest_place_m, kecamatan, hist, corroborating, exif_mismatch_m, created_at(dt), lat, lon"""
    faktor, flags = [], []
    sev = llm["severity"]
    conf = llm["confidence"]

    # ---- 1. penurunan/pengecualian ----------------------------------------
    # Additional early rejection rule: if no visible flame and smoke coverage is very low, treat as non‑karhutla
    if not llm.get("visible_flame", False) and llm.get("smoke_coverage_pct", 0) < 10:
        # Force classification as not a fire
        llm["is_fire"] = False
    if llm.get("indikasi_foto_palsu"):
        flags.append("INDIKASI_FOTO_PALSU")
    if ctx.get("exif_mismatch_m") and ctx["exif_mismatch_m"] > Config.EXIF_MISMATCH_M:
        flags.append("EXIF_GPS_TIDAK_COCOK")
    if llm.get("ketidaksesuaian_deskripsi"):
        flags.append("DESKRIPSI_TIDAK_SESUAI_FOTO")
    if llm["kualitas_foto"] == "buruk":
        flags.append("FOTO_BURUK")
    if llm.get("source", "").startswith("heuristic"):
        flags.append("TANPA_LLM_ONLINE")

    # ---- 2. eskalasi kontekstual ------------------------------------------
    escalate = 0
    if llm["is_fire"]:
        if ctx["corroborating"] >= 2:
            escalate += 1
            faktor.append(f"{ctx['corroborating']} laporan lain dari radius {Config.DUPLICATE_RADIUS_M} m "
                          f"dalam {Config.DUPLICATE_WINDOW_MIN} menit terakhir (korobrasi)")
        if ctx["nearest_place_m"] <= 1000 and sev != "Tinggi":
            escalate += 1
            faktor.append(f"lokasi hanya {ctx['nearest_place_m']:.0f} m dari {ctx['nearest_place']} (risiko pemukiman)")
        if is_dry_season(ctx["created_at"]) and sev == "Sedang" and llm["smoke_coverage_pct"] >= 40:
            escalate += 1
            faktor.append("musim kemarau + asap luas → api mudah menjalar")
    final_sev = LEVELS[min(LEVELS.index(sev) + escalate, 2)] if llm["is_fire"] else sev

    # ---- 3. keputusan akhir -----------------------------------------------
    manual_reasons = []
    if conf < Config.MIN_CONFIDENCE:
        manual_reasons.append(f"confidence AI rendah ({conf:.2f} < {Config.MIN_CONFIDENCE})")
    if "INDIKASI_FOTO_PALSU" in flags or "EXIF_GPS_TIDAK_COCOK" in flags:
        manual_reasons.append("indikasi manipulasi foto/GPS")
    if llm["kualitas_foto"] == "buruk":
        manual_reasons.append("kualitas foto buruk (gelap/buram)")

    if not llm["is_fire"] and not manual_reasons:
        status = "DITOLAK_AI"
    elif manual_reasons:
        # Prinsip kehati-hatian: ragu → manusia memutuskan (hindari false negative fatal)
        status = "TINJAU_MANUAL"
    elif final_sev == "Tinggi":
        status = "ALERT_MERAH"
    elif final_sev == "Sedang":
        status = "ALERT_KUNING"
    else:
        status = "MONITOR"

    # ---- 4. Explainable AI ------------------------------------------------
    xai = _xai(status, final_sev, llm, ctx, faktor, manual_reasons, flags)
    rec = recommend(status, final_sev, llm, ctx)
    return {"final_status": status, "final_severity": final_sev, "xai_text": xai,
            "recommendation": rec, "flags": flags, "manual_reasons": manual_reasons}


def _xai(status, sev, llm, ctx, faktor, manual_reasons, flags):
    parts = []
    head = {
        "ALERT_MERAH": f"Sistem mengklasifikasikan laporan ini sebagai keparahan {sev.upper()} (ALERT MERAH)",
        "ALERT_KUNING": f"Sistem mengklasifikasikan laporan ini sebagai keparahan {sev.upper()} (ALERT KUNING)",
        "MONITOR": "Sistem mengklasifikasikan laporan ini sebagai risiko RENDAH (pantau)",
        "TINJAU_MANUAL": "Sistem TIDAK memutuskan otomatis dan meneruskan ke operator manusia",
        "DITOLAK_AI": "Sistem menolak laporan ini karena AI tidak menemukan indikasi karhutla nyata",
    }[status]
    parts.append(head + ".")
    bukti = []
    if llm["visible_flame"]:
        bukti.append("nyala api terlihat pada foto")
    if llm["smoke_coverage_pct"]:
        bukti.append(f"asap menutupi ±{llm['smoke_coverage_pct']}% area foto")
    if llm["objek_terdeteksi"]:
        bukti.append("objek terdeteksi: " + ", ".join(map(str, llm["objek_terdeteksi"][:5])))
    bukti.append(f"proksimitas {ctx['nearest_place_m']:.0f} m dari {ctx['nearest_place']}")
    parts.append("Bukti: " + "; ".join(bukti) + ".")
    h = ctx["hist"]
    if h["jumlah"]:
        parts.append(f"Konteks historis: {h['jumlah']} laporan (di dataset bersih) dalam radius "
                     f"{h['radius_m'] / 1000:.0f} km, {h['tinggi']} di antaranya keparahan Tinggi.")
    if faktor:
        parts.append("Faktor eskalasi: " + "; ".join(faktor) + ".")
    if manual_reasons:
        parts.append("Alasan tinjau manual: " + "; ".join(manual_reasons) + ".")
    if llm.get("reasoning"):
        parts.append("Alasan AI: " + llm["reasoning"])
    parts.append(f"Confidence AI {llm['confidence']:.2f} (sumber: {llm.get('source', '-')}).")
    if flags:
        parts.append("Flag: " + ", ".join(flags) + ".")
    return " ".join(parts)


def recommend(status, sev, llm, ctx) -> str:
    """Modul rekomendasi tindakan untuk Damkar Minahasa Utara."""
    lat, lon = ctx["lat"], ctx["lon"]
    jarak_pos = haversine_m(lat, lon, POS_DAMKAR["lat"], POS_DAMKAR["lon"]) / 1000
    eta = max(5, round(jarak_pos / 0.5))  # asumsi ±30 km/jam di jalan Minut
    maps = f"https://maps.google.com/?q={lat:.6f},{lon:.6f}"
    dekat = ctx["nearest_place_m"] <= 1000
    if status == "ALERT_MERAH":
        unit = 3 if (ctx["corroborating"] >= 2 or dekat) else 2
        txt = (f"Laporan terverifikasi AI dengan keparahan TINGGI. Kirim SEGERA {unit} unit mobil pemadam "
               f"dari {POS_DAMKAR['nama']} (jarak ±{jarak_pos:.1f} km, estimasi tiba ±{eta} menit). ")
        if dekat:
            txt += f"Lokasi dekat pemukiman {ctx['nearest_place']}: hubungi BPBD Minut untuk evakuasi antisipatif. "
        if is_dry_season(ctx["created_at"]):
            txt += "Musim kemarau: siapkan unit tambahan/tangki air & koordinasi dengan Polsek/Koramil setempat. "
        return txt + f"Titik koordinat: {maps}"
    if status == "ALERT_KUNING":
        return (f"Kirim 1 unit patroli/pemadam untuk verifikasi lapangan (jarak ±{jarak_pos:.1f} km, ±{eta} menit). "
                f"Hubungi pelapor untuk konfirmasi, pantau perkembangan tiap 15 menit; naikkan ke ALERT MERAH jika api menjalar. {maps}")
    if status == "MONITOR":
        return ("Belum perlu mengerahkan armada. Catat di log, minta pelapor mengirim foto pembaruan dalam 30 menit, "
                "dan berikan edukasi pembakaran terkendali/larangan membakar lahan.")
    if status == "TINJAU_MANUAL":
        return ("Operator Damkar menghubungi pelapor (telepon/WhatsApp), meminta foto/video ulang dengan pencahayaan baik, "
                "dan membandingkan dengan laporan lain di sekitar. Jika di malam hari/ragu, utamakan keselamatan: "
                f"kirim 1 unit verifikasi bila ada laporan pendukung. {maps}")
    if status == "DITOLAK_AI":
        return ("Arsipkan laporan; tidak ada pengerahan armada. Catat identitas pelapor untuk pola laporan iseng/berulang "
                "dan lakukan edukasi bila perlu.")
    return "Tidak ada tindakan."
