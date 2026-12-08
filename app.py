
"""
Sistem Pelaporan Karhutla Kabupaten Minahasa Utara – Flask app (localhost:5000).

Rute utama:
  /                 Form pelapor (GPS + foto)
  /dashboard        Command Center Damkar
  /dataset          Kualitas dataset & preprocessing
  /rca              RCA + Fishbone
  /kegagalan-ai     Analisis kegagalan AI
  /api/*            Endpoint JSON dan aksi laporan
"""

import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd

from flask import (
    Flask,
    jsonify,
    redirect,
    render_template,
    request,
    url_for
)

from PIL import Image

from config import Config
from modules import database as db
from modules import decision, llm_service, notifier

from modules.geo import (
    MINUT_BBOX,
    nearest_landmark,
    nearest_settlement,
    haversine_m
)

from modules.preprocessing import (
    clean_dataset,
    historical_context,
    validate_report_input
)


app = Flask(__name__)
app.config.from_object(Config)

Config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

db.init_db()

_clean_cache = {
    "df": None,
    "rej": None,
    "rep": None
}


# ------------------------------------------------------------------
# DATASET CACHE
# ------------------------------------------------------------------

def get_clean_data(force=False):
    if force or _clean_cache["df"] is None:

        if Config.DATASET_RAW.exists():
            raw = pd.read_csv(Config.DATASET_RAW)

            df, rej, rep = clean_dataset(raw)

            df.to_csv(Config.DATASET_CLEAN, index=False)

            _clean_cache.update(
                df=df,
                rej=rej,
                rep=rep
            )

        else:
            _clean_cache.update(
                df=pd.DataFrame(),
                rej=pd.DataFrame(),
                rep=None
            )

    return (
        _clean_cache["df"],
        _clean_cache["rej"],
        _clean_cache["rep"]
    )


# ------------------------------------------------------------------
# HELPERS
# ------------------------------------------------------------------

def exif_gps(path):
    """Ambil koordinat GPS dari EXIF foto jika tersedia."""

    try:
        with Image.open(path) as im:
            exif = im.getexif()
            g = exif.get_ifd(0x8825)

        if not g or 2 not in g or 4 not in g:
            return None

        def dms(v, ref):
            d = (
                float(v[0])
                + float(v[1]) / 60
                + float(v[2]) / 3600
            )

            return -d if ref in ("S", "W") else d

        return (
            dms(g[2], g.get(1, "N")),
            dms(g[4], g.get(3, "E"))
        )

    except Exception:
        return None


def save_image(file):
    """Menyimpan foto laporan."""

    ext = (
        file.filename.rsplit(".", 1)[-1]
        if "." in file.filename
        else ""
    ).lower()

    if ext not in Config.ALLOWED_EXT:
        raise ValueError("Format foto harus JPG/PNG/WEBP")

    name = (
        f"{datetime.now():%Y%m%d_%H%M%S}_"
        f"{uuid.uuid4().hex[:6]}.{ext}"
    )

    path = Config.UPLOAD_DIR / name

    file.save(path)

    try:
        with Image.open(path) as im:
            im.verify()

    except Exception:
        path.unlink(missing_ok=True)
        raise ValueError("File bukan gambar yang valid")

    return path, f"uploads/{name}"


# ------------------------------------------------------------------
# DELETE IMAGE HELPER
# ------------------------------------------------------------------

def delete_report_image(image_path):
    """
    Menghapus foto laporan dari folder uploads.

    Hanya file di dalam folder upload aplikasi
    yang boleh dihapus.
    """

    if not image_path:
        return

    try:
        filename = Path(image_path).name

        upload_dir = Config.UPLOAD_DIR.resolve()
        photo_file = (upload_dir / filename).resolve()

        # Pastikan file berada di dalam folder uploads
        if photo_file.parent != upload_dir:
            app.logger.warning(
                "Penghapusan foto ditolak: path tidak valid."
            )
            return

        if photo_file.is_file():
            photo_file.unlink()

    except OSError as e:
        app.logger.error(
            f"Gagal menghapus foto laporan: {e}"
        )


# ------------------------------------------------------------------
# REPORT PROCESSING
# ------------------------------------------------------------------

def process_report(form, file):
    """
    Pipeline lengkap:
    validasi -> LLM -> keputusan -> simpan -> notifikasi.
    """

    now = datetime.now()

    created = now.isoformat(timespec="seconds")

    desc = (
        form.get("description") or ""
    ).strip()[:1000]

    base = {
        "created_at": created,
        "reporter_name": (
            form.get("name") or ""
        ).strip()[:80],

        "phone": (
            form.get("phone") or ""
        ).strip()[:30],

        "description": desc
    }

    # 1. PREPROCESSING / VALIDASI KOORDINAT

    v = validate_report_input(
        form.get("lat"),
        form.get("lon")
    )

    img_path = None
    img_rel = None

    if file and file.filename:
        img_path, img_rel = save_image(file)

    if not v["ok"]:

        label = decision.STATUS_LABEL.get(
            v["status"],
            v["status"]
        )

        status = (
            "DI_LUAR_WILAYAH"
            if v["status"] == "DI_LUAR_WILAYAH"
            else "KOORDINAT_TIDAK_VALID"
        )

        rid = db.insert_report({
            **base,

            "lat": v["lat"],
            "lon": v["lon"],

            "image_path": img_rel,

            "validation_status": v["status"],
            "validation_reason": v["alasan"],

            "final_status": status,
            "severity": "-",
            "is_fire": 0,
            "confidence": 0,

            "nearest_place": "-",
            "nearest_place_m": 0,
            "kecamatan": "-",

            "xai_text": (
                "Laporan ditolak pada tahap preprocessing: "
                f"{v['alasan']}."
            ),

            "recommendation": (
                "Teruskan informasi ke Damkar/BPBD wilayah "
                "terkait bila ada indikasi kebakaran nyata."
                if status == "DI_LUAR_WILAYAH"
                else "Minta pelapor mengaktifkan GPS dan mengirim ulang."
            ),

            "llm_source": "-",
            "llm_json": "{}",
            "flags": "[]",

            "handled": 1
        })

        return db.get_report(rid)

    if not img_path:
        raise ValueError(
            "Foto kejadian wajib diunggah"
        )

    # 2. KONTEKS LOKASI

    lat = v["lat"]
    lon = v["lon"]

    place, dist = nearest_settlement(
        lat,
        lon
    )

    lm, _ = nearest_landmark(
        lat,
        lon
    )

    df_clean, _, _ = get_clean_data()

    hist = historical_context(
        df_clean,
        lat,
        lon
    )

    corro = db.nearby_recent(
        lat,
        lon,
        Config.DUPLICATE_RADIUS_M,
        Config.DUPLICATE_WINDOW_MIN
    )

    gps = exif_gps(img_path)

    exif_diff = (
        haversine_m(
            lat,
            lon,
            gps[0],
            gps[1]
        )
        if gps else None
    )

    # 3. ANALISIS LLM

    llm = llm_service.analyze(
        img_path,
        desc,
        now.strftime("%Y-%m-%d %H:%M:%S"),
        lat,
        lon,
        place["nama"]
    )

    # 4. KEPUTUSAN + XAI + REKOMENDASI

    ctx = {
        "nearest_place": place["nama"],
        "nearest_place_m": dist,
        "kecamatan": lm["kecamatan"],
        "hist": hist,
        "corroborating": len(corro),
        "exif_mismatch_m": exif_diff,
        "created_at": now,
        "lat": lat,
        "lon": lon
    }

    dec = decision.decide(
        llm,
        ctx
    )

    import json

    rid = db.insert_report({
        **base,

        "lat": lat,
        "lon": lon,

        "image_path": img_rel,

        "nearest_place": place["nama"],
        "nearest_place_m": dist,
        "kecamatan": lm["kecamatan"],

        "validation_status": "VALID",
        "validation_reason": v["alasan"],

        "llm_source": llm["source"],

        "llm_json": json.dumps(
            llm,
            ensure_ascii=False
        ),

        "is_fire": int(llm["is_fire"]),

        "severity": (
            dec["final_severity"]
            if llm["is_fire"]
            else llm["severity"]
        ),

        "confidence": llm["confidence"],

        "final_status": dec["final_status"],

        "xai_text": dec["xai_text"],

        "recommendation": dec["recommendation"],

        "flags": json.dumps({
            "flags": dec["flags"],
            "korobrasi": corro,
            "exif_gps": gps,
            "exif_selisih_m": exif_diff,
            "hist": hist
        }),

        "handled": (
            0
            if dec["final_status"] in (
                "ALERT_MERAH",
                "ALERT_KUNING",
                "TINJAU_MANUAL"
            )
            else 1
        )
    })

    # 5. NOTIFIKASI DAMKAR

    rep = db.get_report(rid)

    if dec["final_status"] in (
        "ALERT_MERAH",
        "ALERT_KUNING"
    ):

        info = notifier.notify_damkar(rep)

        db.update_report(
            rid,
            notified=1,
            notify_info=json.dumps(
                info,
                ensure_ascii=False
            )
        )

        rep = db.get_report(rid)

    return rep


# ------------------------------------------------------------------
# MAP
# ------------------------------------------------------------------

def build_map(reports):

    try:
        import folium

    except ImportError:
        return (
            "<p class='muted'>Install "
            "<code>folium</code> (pip install folium) "
            "untuk menampilkan peta.</p>"
        )

    center = [
        (
            MINUT_BBOX["lat_min"]
            + MINUT_BBOX["lat_max"]
        ) / 2 - 0.12,

        (
            MINUT_BBOX["lon_min"]
            + MINUT_BBOX["lon_max"]
        ) / 2
    ]

    m = folium.Map(
        location=center,
        zoom_start=10,
        tiles="OpenStreetMap",
        control_scale=True
    )

    colors = {
        "ALERT_MERAH": "red",
        "ALERT_KUNING": "orange",
        "MONITOR": "green",
        "TINJAU_MANUAL": "blue"
    }

    pts = []

    for r in reports:

        if (
            r["final_status"] not in colors
            or r["lat"] is None
        ):
            continue

        popup = (
            f"<b>#{r['id']} – "
            f"{decision.STATUS_LABEL[r['final_status']]}</b><br>"
            f"{r['created_at']}<br>"
            f"{r['nearest_place_m']:.0f} m dari "
            f"{r['nearest_place']}<br>"
            f"{r['description'][:100]}"
        )

        folium.Marker(
            [r["lat"], r["lon"]],

            popup=folium.Popup(
                popup,
                max_width=280
            ),

            tooltip=(
                f"#{r['id']} {r['final_status']}"
            ),

            icon=folium.Icon(
                color=colors[r["final_status"]],
                icon="fire",
                prefix="fa"
            )

        ).add_to(m)

        if r["final_status"] == "ALERT_MERAH":

            folium.Circle(
                [r["lat"], r["lon"]],
                radius=500,
                color="red",
                fill=True,
                fill_opacity=0.15
            ).add_to(m)

        pts.append([
            r["lat"],
            r["lon"]
        ])

    if pts:
        m.fit_bounds(
            pts,
            max_zoom=13
        )

    return m._repr_html_()


# ------------------------------------------------------------------
# MAIN ROUTES
# ------------------------------------------------------------------

@app.route("/")
def index():

    return render_template(
        "report.html",
        bbox=MINUT_BBOX,

        mode=(
            "Gemini"
            if Config.GEMINI_API_KEY
            and not Config.FORCE_OFFLINE_MODE
            else "Offline (heuristik)"
        )
    )


# ------------------------------------------------------------------
# API REPORT
# ------------------------------------------------------------------

@app.post("/api/report")
def api_report():

    try:

        rep = process_report(
            request.form,
            request.files.get("photo")
        )

    except ValueError as e:

        return jsonify({
            "ok": False,
            "error": str(e)
        }), 400

    return jsonify({
        "ok": True,
        "id": rep["id"],
        "status": rep["final_status"],

        "label": decision.STATUS_LABEL.get(
            rep["final_status"],
            rep["final_status"]
        ),

        "severity": rep["severity"],
        "xai": rep["xai_text"],
        "recommendation": rep["recommendation"],
        "source": rep["llm_source"],
        "notified": bool(rep["notified"])
    })


# ------------------------------------------------------------------
# DASHBOARD
# ------------------------------------------------------------------

@app.route("/dashboard")
def dashboard():

    reports = db.list_reports()

    counts = db.count_by_status()

    open_alerts = [
        r for r in reports
        if (
            r["final_status"] == "ALERT_MERAH"
            and not r["handled"]
        )
    ]

    return render_template(
        "dashboard.html",

        reports=reports,
        counts=counts,
        open_alerts=open_alerts,

        map_html=build_map(reports),

        labels=decision.STATUS_LABEL,

        max_id=max(
            [r["id"] for r in reports],
            default=0
        )
    )


# ------------------------------------------------------------------
# API REPORTS
# ------------------------------------------------------------------

@app.get("/api/reports")
def api_reports():

    return jsonify(
        db.list_reports()
    )


@app.get("/api/summary")
def api_summary():

    reports = db.list_reports(50)

    return jsonify({
        "max_id": max(
            [r["id"] for r in reports],
            default=0
        ),

        "open_red": sum(
            1 for r in reports
            if (
                r["final_status"] == "ALERT_MERAH"
                and not r["handled"]
            )
        )
    })


# ------------------------------------------------------------------
# MARK REPORT AS HANDLED
# ------------------------------------------------------------------

@app.post("/api/report/<int:rid>/handled")
def api_handled(rid):

    report = db.get_report(rid)

    if not report:
        return redirect(
            url_for("dashboard")
        )

    db.update_report(
        rid,
        handled=1
    )

    return redirect(
        url_for("dashboard")
    )


# ------------------------------------------------------------------
# DELETE REPORT
# ------------------------------------------------------------------

@app.post("/api/report/<int:rid>/delete")
def api_delete_report(rid):
    """
    Menghapus laporan berdasarkan ID.

    Proses:
    1. Memeriksa apakah laporan tersedia.
    2. Mengambil lokasi foto.
    3. Menghapus laporan dari database.
    4. Menghapus foto terkait.
    5. Kembali ke Dashboard.
    """

    # 1. Ambil laporan berdasarkan ID
    report = db.get_report(rid)

    if not report:

        app.logger.warning(
            f"Laporan #{rid} tidak ditemukan."
        )

        return redirect(
            url_for("dashboard")
        )

    # 2. Simpan lokasi foto sebelum penghapusan
    image_path = report.get(
        "image_path"
    )

    # 3. Hapus laporan dari database
    deleted = db.delete_report(rid)

    # 4. Hapus foto jika database berhasil dihapus
    if deleted and image_path:

        delete_report_image(
            image_path
        )

    if deleted:

        app.logger.info(
            f"Laporan #{rid} berhasil dihapus."
        )

    else:

        app.logger.warning(
            f"Laporan #{rid} gagal dihapus."
        )

    # 5. Kembali ke Dashboard
    return redirect(
        url_for("dashboard")
    )


# ------------------------------------------------------------------
# EXPORT LAPORAN
# ------------------------------------------------------------------

@app.route("/report/csv")
def report_csv():
    from modules.report import export_csv
    return export_csv()


@app.route("/report/html")
def report_html():
    from modules.report import export_html
    return export_html()


# ------------------------------------------------------------------
# DATASET
# ------------------------------------------------------------------

@app.route("/dataset")
def dataset_page():

    if request.args.get("reprocess"):
        get_clean_data(force=True)

    df, rej, rep = get_clean_data()

    sev = (
        df["tingkat_keparahan"].value_counts().to_dict()
        if len(df)
        else {}
    )

    return render_template(
        "dataset.html",

        rep=rep,
        sev=sev,

        clean=(
            df.head(10).to_dict("records")
            if len(df)
            else []
        ),

        rejected=(
            rej[
                [
                    "id_laporan",
                    "latitude",
                    "longitude",
                    "deskripsi_pelapor",
                    "alasan_ditolak"
                ]
            ].to_dict("records")
            if rej is not None and len(rej)
            else []
        )
    )


# ------------------------------------------------------------------
# RCA
# ------------------------------------------------------------------

@app.route("/rca")
def rca():

    return render_template(
        "rca.html"
    )


# ------------------------------------------------------------------
# ANALISIS KEGAGALAN AI
# ------------------------------------------------------------------

@app.route("/kegagalan-ai")
@app.route("/kegagalan-ai/")
def failures():

    return render_template(
        "failures.html"
    )


# ------------------------------------------------------------------
# TEMPLATE FILTER
# ------------------------------------------------------------------

@app.template_filter("pct")
def pct(v):

    try:
        return f"{float(v) * 100:.0f}%"

    except (TypeError, ValueError):
        return "-"


# ------------------------------------------------------------------
# RUN APPLICATION
# ------------------------------------------------------------------

if __name__ == "__main__":

    get_clean_data()

    print(
        "\n  Karhutla Minut berjalan di http://localhost:5000\n"
        f"  Mode analisis: "
        f"{'Gemini' if Config.GEMINI_API_KEY and not Config.FORCE_OFFLINE_MODE else 'Offline heuristik (isi GEMINI_API_KEY di .env untuk LLM)'}\n"
    )

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False
    )
