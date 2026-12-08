"""Penerusan laporan ke Damkar Minahasa Utara.

Kanal: (1) alert visual di dashboard (selalu), (2) log file, (3) WhatsApp via webhook gateway (opsional).
"""
import json
from datetime import datetime

import requests

from config import Config


def format_message(r: dict) -> str:
    return (
        "🚨 *LAPORAN KARHUTLA – MINAHASA UTARA* 🚨\n"
        f"ID: #{r['id']}  |  Waktu: {r['created_at']}\n"
        f"Status: {r['final_status']}  |  Keparahan: {r['severity']}\n"
        f"Lokasi: {r['lat']:.6f}, {r['lon']:.6f} (±{r['nearest_place_m']:.0f} m dari {r['nearest_place']})\n"
        f"Peta: https://maps.google.com/?q={r['lat']:.6f},{r['lon']:.6f}\n"
        f"Pelapor: {r.get('reporter_name') or '-'} ({r.get('phone') or '-'})\n"
        f"Analisis AI: {r['xai_text'][:350]}\n"
        f"Rekomendasi: {r['recommendation'][:350]}"
    )


def notify_damkar(r: dict) -> dict:
    """Notify Damkar via multiple channels.

    - Always logs to the dashboard channel (frontend reads the log).
    - Writes a local log file.
    - Sends WhatsApp if configured.
    - Sends Telegram if token and chat_id are configured.
    """
    msg = format_message(r)
    info = {"channels": ["dashboard"], "ok": True, "message": msg}
    # Log file
    Config.LOG_DIR.mkdir(exist_ok=True)
    with open(Config.LOG_DIR / "notifications.log", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now().isoformat(timespec='seconds')}]\n{msg}\n{'-' * 60}\n")
    info["channels"].append("log")
    # WhatsApp
    if Config.WHATSAPP_WEBHOOK_URL:
        try:
            resp = requests.post(
                Config.WHATSAPP_WEBHOOK_URL,
                json={"target": Config.WHATSAPP_TARGET, "message": msg},
                timeout=8,
            )
            info["channels"].append(f"whatsapp(HTTP {resp.status_code})")
            info["ok"] = resp.ok
        except requests.RequestException as e:
            info["channels"].append("whatsapp(GAGAL)")
            info["ok"] = False
            info["error"] = str(e)[:150]
    # Telegram
    if getattr(Config, "TELEGRAM_BOT_TOKEN", None) and getattr(Config, "TELEGRAM_CHAT_ID", None):
        try:
            telegram_url = f"https://api.telegram.org/bot{Config.TELEGRAM_BOT_TOKEN}/sendMessage"
            resp = requests.post(
                telegram_url,
                json={"chat_id": Config.TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "Markdown"},
                timeout=8,
            )
            info["channels"].append(f"telegram(HTTP {resp.status_code})")
            info["ok"] = info["ok"] and resp.ok
        except requests.RequestException as e:
            info["channels"].append("telegram(GAGAL)")
            info["ok"] = False
            info["error"] = str(e)[:150]
    return info
