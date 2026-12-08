"""Uji otomatis: python -m unittest discover -s tests -v   (jalankan dari folder project)"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["FORCE_OFFLINE_MODE"] = "1"

from config import Config  # noqa: E402
Config.DB_PATH = Path(tempfile.mkdtemp()) / "test.db"
Config.LOG_DIR = Path(tempfile.mkdtemp())
Config.UPLOAD_DIR = Path(tempfile.mkdtemp())

from app import app  # noqa: E402
from modules.geo import check_in_minut  # noqa: E402

IMG = ROOT / "data" / "demo_images"


class T(unittest.TestCase):
    def setUp(self):
        self.c = app.test_client()

    def post(self, lat, lon, img, desc):
        with open(IMG / img, "rb") as f:
            return self.c.post("/api/report", data={"lat": lat, "lon": lon, "description": desc,
                                                    "photo": (f, img)}, content_type="multipart/form-data").get_json()

    def test_geofence(self):
        self.assertTrue(check_in_minut(1.4150, 124.9870)[0])      # Airmadidi
        self.assertFalse(check_in_minut(1.4930, 124.8413)[0])     # Manado
        self.assertFalse(check_in_minut(1.4404, 125.1824)[0])     # Bitung
        self.assertFalse(check_in_minut(-6.2088, 106.8456)[0])    # Jakarta

    def test_scenario_valid(self):
        j = self.post(1.4667, 125.0333, "01_kebakaran_besar.jpg", "Api besar meluas, asap pekat, angin kencang")
        self.assertTrue(j["ok"]); self.assertIn(j["status"], ("ALERT_MERAH", "ALERT_KUNING"))
        self.assertTrue(j["notified"])

    def test_scenario_fake(self):
        j = self.post(1.4150, 124.9870, "02_barbeque_api_kecil.jpg", "bbq sate api unggun kecil terkendali")
        self.assertIn(j["status"], ("DITOLAK_AI", "MONITOR", "TINJAU_MANUAL"))
        self.assertNotEqual(j["status"], "ALERT_MERAH")

    def test_scenario_out_of_area(self):
        j = self.post(-6.2088, 106.8456, "01_kebakaran_besar.jpg", "api besar")
        self.assertEqual(j["status"], "DI_LUAR_WILAYAH")

    def test_night_goes_manual(self):
        j = self.post(1.4150, 124.9870, "03_gelap_malam.jpg", "ada api tapi gelap")
        self.assertEqual(j["status"], "TINJAU_MANUAL")

    def test_pages(self):
        for p in ("/", "/dashboard", "/dataset", "/rca", "/kegagalan-ai", "/api/reports", "/api/summary"):
            self.assertEqual(self.c.get(p).status_code, 200, p)


if __name__ == "__main__":
    unittest.main()
