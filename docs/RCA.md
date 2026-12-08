# Root Cause Analysis – Pelaporan Karhutla Minahasa Utara

**Masalah:** Respons Damkar Minahasa Utara terhadap laporan karhutla terlambat dan tidak efisien.

**Metode:** 5 Whys + Fishbone (6M disesuaikan: Manusia, Metode, Lingkungan, Mesin/Teknologi, Data, Manajemen).

## 5 Whys
1. Mengapa respons terlambat? → Armada berangkat setelah lokasi & keparahan dipastikan.
2. Mengapa verifikasi lama? → Laporan verbal via telepon, tanpa foto/koordinat; operator menelepon balik.
3. Mengapa tanpa foto & koordinat? → Tidak ada kanal pelaporan terstruktur yang menangkap GPS, waktu, bukti visual.
4. Mengapa tidak bisa disaring cepat? → Tidak ada triase otomatis; laporan palsu & ganda bercampur laporan nyata.
5. **Akar masalah:** tidak ada sistem pelaporan terpusat berbasis lokasi + triase AI yang dapat dijelaskan.

## Fishbone
Lihat `docs/fishbone.svg` (dapat dibuka di draw.io: File → Open from → Device, atau Extras → Edit Diagram).

| Kategori | Potensi penyebab |
|---|---|
| Manusia | warga panik & informasi tidak jelas; laporan iseng; pelapor tak tahu lokasi presisi; operator kewalahan |
| Metode | verifikasi manual; tidak ada SOP triase; lapor tanpa foto; tidak ada deteksi laporan ganda |
| Lingkungan | kemarau & angin kencang; medan sulit (lereng Klabat); vegetasi mudah terbakar; akses jauh |
| Mesin/Teknologi | telepon sibuk; tanpa GPS otomatis; sinyal lemah; tanpa dashboard terpusat |
| Data | data historis tidak terstruktur; tanpa peta rawan; foto buram/malam; format laporan tidak baku |
| Manajemen | pos terbatas; koordinasi BPBD–Damkar lambat; armada terbatas; edukasi minim |

> Seluruh penyebab adalah hipotesis awal; validasi dengan wawancara Damkar/BPBD Minut dan data kejadian sebenarnya.
