# Laporan Exercise – Sistem Pelaporan & Triase Karhutla Minahasa Utara

## 1. Latar Belakang & Masalah
Kebakaran hutan dan lahan (karhutla) di Minahasa Utara – terutama pada musim kemarau di sekitar Gunung Klabat, Airmadidi, dan Likupang – membutuhkan respons cepat. Laporan via telepon sering tidak akurat (lokasi tidak presisi, tanpa bukti), bercampur laporan iseng, sehingga verifikasi manual memperlambat keberangkatan Damkar.

## 2. RCA & Fishbone
Lihat `docs/RCA.md` dan `docs/fishbone.svg`. Akar masalah: tidak ada kanal pelaporan terstruktur berbasis lokasi dengan triase otomatis yang dapat dijelaskan.

## 3. Arsitektur Sistem
```
Browser pelapor (HTML/JS: GPS + foto + waktu)
        │ POST /api/report
        ▼
Flask (app.py) ──► preprocessing.validate_report_input (bbox Minut, exclude Manado/Bitung)
        │             └─ ditolak? → simpan sebagai DI_LUAR_WILAYAH
        ├──► konteks: landmark terdekat, dataset historis bersih, korobrasi laporan, EXIF GPS
        ├──► llm_service.analyze ──► Gemini (multimodal, JSON) │ fallback heuristik offline
        ├──► decision.decide ──► status + Explainable AI + rekomendasi
        ├──► database (SQLite)
        └──► notifier ──► Dashboard / log / WhatsApp webhook
Dashboard Command Center (Flask + folium) ◄── SQLite
```
Pembagian peran: LLM *menilai* (is_fire, severity, confidence, alasan); aturan Python *memutuskan* sehingga dapat diaudit dan tahan terhadap manipulasi teks.

## 4. Dataset & Preprocessing
`data/dataset_karhutla.csv`: 130 baris dummy (Tanggal, Waktu, Lat, Lon, Deskripsi, Keparahan, Status) dengan data kotor sengaja disisipkan. Langkah: hapus duplikat, koordinat kosong, koreksi lat/lon tertukar, validasi tanggal, filter wilayah Minut (out of bounds), normalisasi label, filter deskripsi pendek. Hasil: lihat halaman `/dataset` (±91% lolos). Dataset bersih dipakai pada keputusan (konteks historis radius 3 km untuk XAI).

## 5. Integrasi LLM & Prompt
System prompt (`modules/prompts.py`): peran, aturan pembeda api nyata vs kabut/BBQ/foto internet, definisi skala keparahan, perlakuan deskripsi sebagai data tidak tepercaya, output JSON dengan skema tetap. Output divalidasi ulang (`normalize`). 

## 6. Logika Pengambilan Keputusan
| Kondisi | Keputusan |
|---|---|
| Koordinat di luar Minut | DI_LUAR_WILAYAH (ditolak) |
| AI: bukan kebakaran & yakin | DITOLAK_AI |
| Confidence < 0.55 / foto buruk / indikasi foto palsu / EXIF GPS tidak cocok | TINJAU_MANUAL |
| Kebakaran, keparahan Tinggi | ALERT_MERAH → forward ke Damkar |
| Kebakaran, Sedang | ALERT_KUNING → verifikasi cepat |
| Kebakaran, Rendah | MONITOR |
Eskalasi: ≥2 laporan korobrasi (500 m/30 mnt), dekat pemukiman ≤1 km, musim kemarau + asap luas.

## 7. Analisis Kegagalan AI
Lima jenis (halaman `/kegagalan-ai`): (1) false positive kabut/cuaca, (2) spoofing GPS/foto internet, (3) low-light false negative, (4) prompt injection, (5) output tidak valid/API down — lengkap dengan mitigasi dan risiko tersisa.

## 8. Rekomendasi untuk Institusi
Dihasilkan otomatis per laporan (jumlah unit, estimasi waktu tiba dari pos, koordinasi BPBD, patroli verifikasi). Rekomendasi kebijakan: (a) integrasikan data BMKG (angin, kelembapan, titik panas FIRMS/BMKG), (b) validasi batas wilayah dengan GeoJSON resmi, (c) pelatihan operator pada kasus TINJAU_MANUAL, (d) evaluasi berkala akurasi AI dengan label operator, (e) sosialisasi kanal pelaporan & sanksi laporan palsu.

## 9. Evaluasi & Keterbatasan
Belum dievaluasi pada foto lapangan Minut dalam jumlah besar; sebaiknya buat set uji ≥100 foto berlabel dan ukur precision/recall (terutama recall kelas Tinggi). Batas wilayah, koordinat landmark/pos, dan dataset historis masih dummy/aproksimasi.

## 10. Demonstrasi
Lihat `docs/SKENARIO_DEMO.md`.
