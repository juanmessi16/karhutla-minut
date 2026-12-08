"""Membuat 3 gambar SINTETIS di data/demo_images/ untuk menguji pipeline dalam mode offline.
Untuk demo sesungguhnya (dan mode Gemini) gunakan FOTO ASLI kebakaran / barbeque."""
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

OUT = Path(__file__).resolve().parent.parent / "data" / "demo_images"
OUT.mkdir(parents=True, exist_ok=True)
random.seed(1)


def base(color):
    return Image.new("RGB", (640, 480), color)


# 1. kebakaran besar sintetis: api oranye + asap abu-abu pekat
im = base((60, 90, 50)); d = ImageDraw.Draw(im)
d.rectangle([0, 0, 640, 220], fill=(120, 120, 122))
for _ in range(60):
    x, y = random.randint(100, 540), random.randint(240, 440)
    r = random.randint(15, 45)
    d.ellipse([x - r, y - r, x + r, y + r], fill=random.choice([(255, 120, 20), (240, 80, 10), (255, 170, 40)]))
im.filter(ImageFilter.GaussianBlur(3)).save(OUT / "01_kebakaran_besar.jpg")

# 2. api kecil terkendali (barbeque)
im = base((70, 100, 60)); d = ImageDraw.Draw(im)
d.ellipse([300, 320, 340, 360], fill=(255, 140, 30))
im.filter(ImageFilter.GaussianBlur(2)).save(OUT / "02_barbeque_api_kecil.jpg")

# 3. foto gelap malam
im = base((8, 8, 10)); ImageDraw.Draw(im).ellipse([310, 300, 330, 320], fill=(40, 20, 10))
im.save(OUT / "03_gelap_malam.jpg")
print("Gambar demo dibuat di", OUT)
