"""Membuat diagram Fishbone (SVG) -> static/fishbone.svg & docs/fishbone.svg.
Jalankan: python scripts/build_fishbone.py  (dapat dibuka/diedit di draw.io / Inkscape)."""
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
W, H, SPINE = 1200, 640, 320
TOP = [("Manusia", 230, ["Warga panik, informasi tidak jelas", "Laporan palsu / iseng", "Pelapor tak tahu lokasi presisi", "Operator kewalahan saat ramai"]),
       ("Metode", 510, ["Verifikasi manual memakan waktu", "Tidak ada SOP triase keparahan", "Lapor via telepon, tanpa foto", "Tidak ada deteksi laporan ganda"]),
       ("Lingkungan", 790, ["Kemarau & angin kencang", "Medan sulit (lereng Klabat)", "Semak/kebun mudah terbakar", "Akses jalan sempit & jauh"])]
BOT = [("Mesin / Teknologi", 230, ["Saluran telepon sering sibuk", "Tidak ada koordinat GPS otomatis", "Sinyal lemah di area hutan", "Tidak ada dashboard terpusat"]),
       ("Data", 510, ["Data historis tidak terstruktur", "Tidak ada peta rawan karhutla", "Foto buram / malam hari", "Format laporan tidak baku"]),
       ("Manajemen", 790, ["Pos Damkar terbatas & tersebar", "Koordinasi BPBD-Damkar lambat", "Armada & personel terbatas", "Edukasi masyarakat minim"])]

o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" font-family="Segoe UI,Arial,sans-serif">',
     f'<rect width="{W}" height="{H}" fill="white"/>',
     f'<line x1="30" y1="{SPINE}" x2="960" y2="{SPINE}" stroke="#1d2733" stroke-width="4"/>',
     f'<polygon points="960,{SPINE-10} 985,{SPINE} 960,{SPINE+10}" fill="#1d2733"/>',
     f'<rect x="985" y="{SPINE-70}" width="200" height="140" rx="10" fill="#b91c1c"/>']
for i, line in enumerate(["Keterlambatan respons", "Damkar Minahasa Utara", "pada laporan karhutla", "(info tidak akurat,", "lokasi tak presisi)"]):
    o.append(f'<text x="1085" y="{SPINE-38+i*22}" fill="white" font-size="14" font-weight="700" text-anchor="middle">{escape(line)}</text>')

def bone(name, x, causes, top):
    y0 = 90 if top else H - 90
    ys = [y0 + (150 if top else -150) * (k + 1) / 5 for k in range(4)]
    o.append(f'<rect x="{x-70}" y="{y0-(32 if top else 0)}" width="140" height="32" rx="6" fill="#1d2733"/>')
    o.append(f'<text x="{x}" y="{y0-(11 if top else -21)}" fill="white" font-size="15" font-weight="700" text-anchor="middle">{escape(name)}</text>')
    y_start = y0
    o.append(f'<line x1="{x}" y1="{y_start}" x2="{x+90}" y2="{SPINE}" stroke="#1d2733" stroke-width="3"/>')
    for y, c in zip([y0 + (SPINE - y0) * (k + 1) / 5 for k in range(4)], causes):
        bx = x + 90 * abs(y - y0) / abs(SPINE - y0)
        o.append(f'<line x1="{bx-60:.0f}" y1="{y:.0f}" x2="{bx:.0f}" y2="{y:.0f}" stroke="#6b7785" stroke-width="1.5"/>')
        o.append(f'<text x="{bx-64:.0f}" y="{y+4:.0f}" font-size="12.5" text-anchor="end" fill="#1d2733">{escape(c)}</text>')

for n, x, c in TOP: bone(n, x, c, True)
for n, x, c in BOT: bone(n, x, c, False)
o.append('</svg>')
svg = "\n".join(o)
for p in (ROOT / "static" / "fishbone.svg", ROOT / "docs" / "fishbone.svg"):
    p.write_text(svg, encoding="utf-8")
print("fishbone.svg dibuat")
