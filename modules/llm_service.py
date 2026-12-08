"""Integrasi LLM Gemini (multimodal) + fallback heuristik offline.

- Mode online  : Gemini (google-genai SDK), output dipaksa JSON.
- Mode offline : heuristik warna (Pillow) + kata kunci, agar aplikasi tetap bisa
                 didemokan tanpa internet/API key. Hasilnya diberi label source="heuristic-offline".
"""
import json
import mimetypes
import re

from PIL import Image

from config import Config
from .prompts import SYSTEM_PROMPT, build_user_prompt

DEFAULTS = {
    "is_fire": False, "severity": "Rendah", "confidence": 0.0, "smoke_coverage_pct": 0,
    "visible_flame": False, "kualitas_foto": "sedang", "indikasi_foto_palsu": False,
    "objek_terdeteksi": [], "ketidaksesuaian_deskripsi": False, "reasoning": "",
}
SEVERITIES = {"rendah": "Rendah", "sedang": "Sedang", "tinggi": "Tinggi"}


def analyze(image_path, description, waktu, lat, lon, nearest_name):
    """Return dict ter-normalisasi + key 'source' dan 'error'."""
    if Config.GEMINI_API_KEY and not Config.FORCE_OFFLINE_MODE:
        try:
            out = _call_gemini(image_path, description, waktu, lat, lon, nearest_name)
            out["source"] = f"gemini:{Config.GEMINI_MODEL}"
            out["error"] = None
            return out
        except Exception as e:  # jaringan, kuota, JSON rusak, dll -> jangan matikan sistem
            out = _heuristic(image_path, description)
            out["source"] = "heuristic-offline"
            out["error"] = f"Gemini gagal ({type(e).__name__}: {str(e)[:120]}); memakai fallback heuristik"
            return out
    out = _heuristic(image_path, description)
    out["source"] = "heuristic-offline"
    out["error"] = None if Config.FORCE_OFFLINE_MODE else "GEMINI_API_KEY belum diisi; memakai heuristik offline"
    return out


# ---------------------------------------------------------------- Gemini
def _call_gemini(image_path, description, waktu, lat, lon, nearest_name):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=Config.GEMINI_API_KEY)
    mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    with open(image_path, "rb") as f:
        img_part = types.Part.from_bytes(data=f.read(), mime_type=mime)
    resp = client.models.generate_content(
        model=Config.GEMINI_MODEL,
        contents=[img_part, build_user_prompt(description, waktu, lat, lon, nearest_name)],
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    return normalize(parse_json(resp.text))


def parse_json(text: str) -> dict:
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not m:
            raise
        return json.loads(m.group(0))


def normalize(raw: dict) -> dict:
    """Validasi skema output LLM -> nilai aman (LLM bisa salah format/halusinasi)."""
    d = dict(DEFAULTS)
    d.update({k: raw[k] for k in DEFAULTS if k in raw})
    d["is_fire"] = str(d["is_fire"]).lower() in ("true", "1", "yes")
    d["visible_flame"] = str(d["visible_flame"]).lower() in ("true", "1", "yes")
    d["indikasi_foto_palsu"] = str(d["indikasi_foto_palsu"]).lower() in ("true", "1", "yes")
    d["ketidaksesuaian_deskripsi"] = str(d["ketidaksesuaian_deskripsi"]).lower() in ("true", "1", "yes")
    d["severity"] = SEVERITIES.get(str(d["severity"]).strip().lower(), "Rendah")
    try:
        d["confidence"] = max(0.0, min(1.0, float(d["confidence"])))
    except (TypeError, ValueError):
        d["confidence"] = 0.0
    try:
        d["smoke_coverage_pct"] = max(0, min(100, int(float(d["smoke_coverage_pct"]))))
    except (TypeError, ValueError):
        d["smoke_coverage_pct"] = 0
    if d["kualitas_foto"] not in ("baik", "sedang", "buruk"):
        d["kualitas_foto"] = "sedang"
    if not isinstance(d["objek_terdeteksi"], list):
        d["objek_terdeteksi"] = [str(d["objek_terdeteksi"])]
    d["reasoning"] = str(d["reasoning"])[:600]
    return d


# ---------------------------------------------------------------- Heuristik offline
LOW_RISK_WORDS = ("bbq", "barbeque", "barbecue", "sate", "api unggun", "bakar sampah", "membakar sampah",
                  "dapur", "masak", "tungku", "terkendali")
HIGH_WORDS = ("besar", "meluas", "menjalar", "pekat", "tebal", "angin kencang", "rumah", "hutan")


def _heuristic(image_path, description):
    desc = (description or "").lower()
    with Image.open(image_path) as im:
        img = im.convert("RGB")
    img.thumbnail((200, 200))
    raw = img.tobytes()
    px = list(zip(raw[0::3], raw[1::3], raw[2::3]))
    n = max(len(px), 1)
    fire = sum(1 for r, g, b in px if r > 200 and 60 < g < 190 and b < 110 and r > g + 40)
    smoke = sum(1 for r, g, b in px if max(r, g, b) - min(r, g, b) < 28 and 70 < (r + g + b) / 3 < 210)
    dark = sum(1 for r, g, b in px if (r + g + b) / 3 < 40)
    fire_pct, smoke_pct, dark_pct = 100 * fire / n, 100 * smoke / n, 100 * dark / n

    quality = "buruk" if dark_pct > 70 else "baik"
    low_kw = any(w in desc for w in LOW_RISK_WORDS)
    high_kw = sum(1 for w in HIGH_WORDS if w in desc)
    score = fire_pct * 2 + smoke_pct * 0.5 + high_kw * 3 - (12 if low_kw else 0)

    is_fire = (fire_pct > 1.5 or smoke_pct > 20) and not (low_kw and fire_pct < 8)
    if score >= 25:
        sev = "Tinggi"
    elif score >= 10:
        sev = "Sedang"
    else:
        sev = "Rendah"
    conf = 0.35 if quality == "buruk" else min(0.9, 0.55 + score / 100)
    objs = (["api"] if fire_pct > 1.5 else []) + (["asap"] if smoke_pct > 20 else [])
    reason = (f"Heuristik offline: piksel api ≈ {fire_pct:.1f}%, piksel asap/abu ≈ {smoke_pct:.1f}%, "
              f"kualitas foto {quality}." + (" Deskripsi memuat indikasi api terkendali (sampah/BBQ/api unggun)." if low_kw else ""))
    out = dict(DEFAULTS)
    out.update({"is_fire": bool(is_fire), "severity": sev if is_fire else "Rendah", "confidence": round(conf, 2),
                "smoke_coverage_pct": int(min(100, smoke_pct)), "visible_flame": fire_pct > 1.5,
                "kualitas_foto": quality, "objek_terdeteksi": objs, "reasoning": reason})
    return out
