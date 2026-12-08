import csv
from flask import Response
from modules import database as db

def export_csv():
    """Export latest alert reports as CSV.

    Returns a Flask ``Response`` streaming CSV rows. Adjust the ``limit``
    if you need more/less records.
    """
    rows = db.fetch_latest_reports(limit=1000)
    header = ['id', 'created_at', 'lat', 'lon', 'severity', 'final_status', 'reporter_name', 'phone']

    def generate():
        # Header
        yield ','.join(header) + '\n'
        # Data rows
        for r in rows:
            yield ','.join(str(r.get(col, '')) for col in header) + '\n'

    return Response(
        generate(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment;filename=karhutla_report.csv'}
    )

def export_html():
    """Render a simple HTML report for optional PDF conversion.
    """
    rows = db.fetch_latest_reports(limit=200)
    # Build a minimal HTML table
    html = ['<html><head><meta charset="UTF-8"><title>Laporan Karhutla</title></head><body>']
    html.append('<h2>Laporan Karhutla – Ringkasan</h2>')
    html.append('<table border="1" cellpadding="4" cellspacing="0">')
    html.append('<tr>' + ''.join(f'<th>{col}</th>' for col in ['ID', 'Waktu', 'Lat', 'Lon', 'Keparahan', 'Status', 'Pelapor', 'Telepon']) + '</tr>')
    for r in rows:
        html.append('<tr>' + ''.join(f'<td>{r.get(col.lower(), "")}</td>' for col in ['ID', 'Created_at', 'Lat', 'Lon', 'Severity', 'Final_status', 'Reporter_name', 'Phone']) + '</tr>')
    html.append('</table></body></html>')
    return '\n'.join(html)

