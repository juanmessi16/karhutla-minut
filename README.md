# 🔥 Sistem Pelaporan Karhutla – Kabupaten Minahasa Utara

Wadah pelaporan kebakaran hutan & lahan: pelapor mengirim **foto + titik koordinat GPS + waktu**, AI (Gemini)
melakukan triase & Explainable AI, lalu laporan diteruskan ke **Damkar Minahasa Utara** lewat Dashboard Command Center
dan (opsional) WhatsApp.

## Menjalankan (localhost:5000)

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env                                # isi GEMINI_API_KEY (gratis di aistudio.google.com/apikey)
python scripts/generate_dataset.py                    # (opsional, dataset dummy sudah ada)
python app.py                                         # buka http://localhost:5000
```
> Jika `pip` terblokir kebijakan Application Control di Windows, gunakan `python -m pip install -r requirements.txt` seperti di atas.

**Linux / macOS:**
```bash
python3 -m venv venv && source venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env                                  # isi GEMINI_API_KEY (gratis di aistudio.google.com/apikey)
python scripts/generate_dataset.py                    # (opsional, dataset dummy sudah ada)
python app.py                                         # buka http://localhost:5000
```
Tanpa API key sistem tetap jalan dalam **mode offline (heuristik)** agar demo tidak gagal; hasil resmi untuk penilaian
sebaiknya memakai Gemini. Uji otomatis: `python -m unittest discover -s tests -v`.

## Struktur
```
karhutla-minut/
├── app.py                    # Flask: rute, pipeline laporan, peta folium
├── config.py                 # konfigurasi & ambang keputusan
├── modules/
│   ├── geo.py                # haversine, validasi wilayah Minut, landmark
│   ├── preprocessing.py      # pembersihan dataset + validasi koordinat + konteks historis
│   ├── prompts.py            # system prompt & prompt terstruktur (JSON)
│   ├── llm_service.py        # Gemini multimodal + fallback heuristik offline
│   ├── decision.py           # aturan keputusan, Explainable AI, rekomendasi
│   ├── notifier.py           # forward ke Damkar (dashboard/log/WhatsApp webhook)
│   └── database.py           # SQLite
├── templates/ static/        # UI: lapor, dashboard, dataset, RCA, kegagalan AI
├── data/dataset_karhutla.csv # dataset dummy (sengaja kotor) → dataset_bersih.csv
├── docs/                     # LAPORAN.md, RCA.md, SKENARIO_DEMO.md, fishbone.svg
├── scripts/ tests/
```

## Pemetaan ke Bobot Penilaian
| Komponen | Bobot | Dipenuhi oleh |
|---|---|---|
| RCA | 5% | `docs/RCA.md`, halaman `/rca` (5 Whys) |
| Fishbone | 5% | `docs/fishbone.svg`, halaman `/rca` (6 kategori) |
| Implementasi Python | 30% | struktur modular, dashboard + peta folium, XAI (`decision.py`), SQLite, tes |
| Integrasi LLM | 10% | `llm_service.py` (Gemini multimodal, JSON, fallback) |
| Dataset & preprocessing | 10% | `preprocessing.py`, halaman `/dataset`; dataset dipakai di keputusan (konteks historis) |
| Analisis keputusan & prompt | 10% | `prompts.py` + `decision.py` (aturan eskalasi, ambang confidence, tinjau manual) |
| 3+ kegagalan AI | 10% | halaman `/kegagalan-ai` (5 kegagalan + mitigasi di kode) |
| Rekomendasi institusi | 5% | `decision.recommend()` tampil di dashboard |
| Laporan | 5% | `docs/LAPORAN.md` |
| Demo & presentasi | 10% | `docs/SKENARIO_DEMO.md` (3 skenario live) |

## Catatan penting (jujur soal batasan)
- Batas wilayah Minut = **aproksimasi** (bbox + pengecualian Manado/Bitung). Untuk produksi pakai GeoJSON resmi.
- Koordinat landmark & pos Damkar adalah perkiraan; sesuaikan dengan data resmi.
- Dataset historis adalah **data dummy**, bukan data resmi Damkar/BPBD.
- Penyebab di RCA/Fishbone berstatus hipotesis; validasi lewat wawancara.
- Model default `gemini-2.5-flash` dapat diganti di `.env` (`GEMINI_MODEL`) bila sudah dipensiunkan Google.
- Notifikasi WhatsApp membutuhkan gateway pihak ketiga (isi `WHATSAPP_WEBHOOK_URL`).
