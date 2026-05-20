"""
helpers/utils.py
Shared utility functions: file download responses and optional Plotly scatter plots.
"""
import csv
import io
from flask import make_response

try:
    import plotly.express as px
    import plotly.io as pio
    _plotly_ok = True
except ImportError:
    _plotly_ok = False


def download_data(rows, filename, filetype="csv"):
    """Return a CSV or TSV download response from a list of rows."""
    delim = "\t" if filetype == "tsv" else ","
    out = io.StringIO()
    writer = csv.writer(out, delimiter=delim)
    for r in rows:
        writer.writerow([str(x) if x is not None else "" for x in r])
    resp = make_response(out.getvalue())
    mime = "text/tab-separated-values" if filetype == "tsv" else "text/csv"
    resp.headers["Content-Disposition"] = f"attachment; filename={filename}"
    resp.headers["Content-Type"] = mime
    return resp


def clinvar_link(var):
    """Wrap a variant name in a clickable ClinVar search link."""
    if not var:
        return "—"
    q = var.strip().replace(" ", "+")
    return (
        f'<a href="https://www.ncbi.nlm.nih.gov/clinvar/?term={q}" '
        f'target="_blank" style="color:#1a4a8a;">{var}</a>'
    )


def scatter_plot(data):
    """
    Build an interactive Plotly scatter plot (LVEF vs Max Wall Thickness).
    Returns an HTML string, or None if plotly is not installed or data is sparse.
    """
    if not _plotly_ok:
        return None
    pts = []
    for row in data:
        ef = row[2] if len(row) > 2 else None
        wall = row[3] if len(row) > 3 else None
        name = row[0] if len(row) > 0 else "?"
        if ef is not None and wall is not None:
            try:
                pts.append(
                    {"variant": name, "LVEF (%)": float(ef), "MaxWall (mm)": float(wall)}
                )
            except (TypeError, ValueError):
                pass
    if len(pts) < 2:
        return None
    fig = px.scatter(
        pts,
        x="LVEF (%)",
        y="MaxWall (mm)",
        hover_data=["variant"],
        title="LVEF vs Wall Thickness",
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs="cdn")
