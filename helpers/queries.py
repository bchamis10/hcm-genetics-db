"""
helpers/queries.py
All database query functions for the HCM Genetics Database.

Page renderers (called on GET) return a rendered HTML template with an empty form.
Data endpoints (called on POST via AJAX) return JSON.
The FHOD3 query uses a traditional GET/POST pattern on a single route.
"""

import os
import sqlite3
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from collections import defaultdict

from flask import request, jsonify, current_app, url_for, render_template

from helpers.db import get_connection
from helpers.utils import scatter_plot, clinvar_link


# ── Shared option lists ────────────────────────────────────────────────────────

CLINVAR_OPTIONS = [
    "Pathogenic",
    "Likely Pathogenic",
    "Pathogenic/Likely Pathogenic",
    "Uncertain Significance",
    "Conflicting",
    "Not Found",
    "Not Applicable",
]

GENE_OPTIONS = [
    "MYH7", "MYBPC3", "TNNT2", "TNNI3",
    "MYL2", "TTN", "PLN", "CSRP3",
    "PTPN11", "PKP2", "DSP",
]

SNP_OPTIONS = [
    ("rs2303510",   "rs2303510 — primary HCM-associated variant (Huggins et al. 2013)"),
    ("rs2848901",   "rs2848901"),
    ("rs144071785", "rs144071785"),
    ("rs151313792", "rs151313792"),
]

VALID_SNPS = {s[0] for s in SNP_OPTIONS}


# ── Helper: save a matplotlib figure to static/plots/ and return its URL ──────

def _save_plot(fig, filename):
    """Save fig to static/plots/<filename> and return a url_for() path."""
    plot_dir = os.path.join(current_app.root_path, "static", "plots")
    os.makedirs(plot_dir, exist_ok=True)
    fig.savefig(os.path.join(plot_dir, filename), dpi=100)
    plt.close(fig)
    return url_for("static", filename=f"plots/{filename}")


# ── QUERY 1: Echo results by genotype ─────────────────────────────────────────
# GET  /query/echo        → render empty form
# POST /query/echo/data   → return JSON

def echo_page():
    return render_template("query_echo.html", clinvar_options=CLINVAR_OPTIONS)


def echo_data():
    gene_input    = request.form.get("gene", "").strip()
    clinvar_input = request.form.get("clinvar", "").strip()

    if not gene_input and not clinvar_input:
        return jsonify({"error": "Please enter a gene name or select a ClinVar classification."})

    conn = cursor = None
    try:
        conn, cursor = get_connection()

        query = """
            SELECT v.variant_name,
                   v.clinvar_adj,
                   e.lv_ef,
                   e.max_wall_thickness,
                   e.rest_gradient_mmhg,
                   e.ivsd,
                   e.lvidd,
                   e.la_dimension
            FROM   id_bridge b
            JOIN   genetic_variants v ON b.genetic_id = v.genetic_id
            JOIN   tissue_bank_echo e ON b.genetic_id = e.genetic_id
            WHERE  1=1
        """
        params = []
        if gene_input:
            query += " AND v.variant_name LIKE ?"
            params.append(f"%{gene_input}%")
        if clinvar_input:
            query += " AND v.clinvar_adj = ?"
            params.append(clinvar_input)
        query += " ORDER BY v.variant_name"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        if not rows:
            return jsonify({"error": "No results found for those search criteria."})

        results = []
        for row in rows:
            var_name = row[0]
            link = clinvar_link(var_name) if var_name else "—"
            results.append([
                link,
                row[1],
                float(row[2]) if row[2] is not None else None,
                float(row[3]) if row[3] is not None else None,
                float(row[4]) if row[4] is not None else None,
                float(row[5]) if row[5] is not None else None,
                float(row[6]) if row[6] is not None else None,
                float(row[7]) if row[7] is not None else None,
            ])

        scatter_html = scatter_plot(rows)

        # Bar chart: mean LV EF per gene
        plot_url = None
        ef_by_gene = defaultdict(list)
        for row in rows:
            gene_label = row[0].split()[0] if row[0] else "Unknown"
            if row[2] is not None:
                ef_by_gene[gene_label].append(float(row[2]))

        if ef_by_gene:
            genes = list(ef_by_gene.keys())[:10]
            means = [sum(ef_by_gene[g]) / len(ef_by_gene[g]) for g in genes]
            fig, ax = plt.subplots(figsize=(8, 4))
            ax.bar(genes, means, color="#4A90D9", edgecolor="#2C5F8A", linewidth=0.8)
            ax.set_xlabel("Gene", fontsize=11)
            ax.set_ylabel("Mean LV EF (%)", fontsize=11)
            ax.set_title("Mean Left Ventricular Ejection Fraction by Gene", fontsize=12)
            ax.set_ylim(0, 100)
            plt.xticks(rotation=30, ha="right")
            plt.tight_layout()
            plot_url = _save_plot(fig, "echo_plot.png")

        return jsonify({"results": results, "plot_url": plot_url, "scatter_html": scatter_html})

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"})
    finally:
        if cursor: cursor.close()
        if conn:   conn.close()


# ── QUERY 2: Clinical events by sarcomere gene ────────────────────────────────
# GET  /query/events        → render empty form
# POST /query/events/data   → return JSON

def events_page():
    return render_template("query_events.html", gene_options=GENE_OPTIONS)


def events_data():
    gene_input = request.form.get("gene", "").strip().upper()

    if not gene_input:
        return jsonify({"error": "Please select or enter a gene name."})

    conn = cursor = None
    try:
        conn, cursor = get_connection()

        query = """
            SELECT s.path_gene,
                   COUNT(*)                      AS n_patients,
                   AVG(s.age_at_diagnosis)       AS mean_dx_age,
                   AVG(s.icd_age)                AS mean_icd_age,
                   AVG(s.afib_age)               AS mean_afib_age,
                   AVG(s.septal_reduction_age)   AS mean_septal_age,
                   AVG(s.death_age)              AS mean_death_age,
                   AVG(s.stroke_age)             AS mean_stroke_age,
                   AVG(s.oohca_age)              AS mean_oohca_age
            FROM   sarcomere_fhod3 s
            WHERE  s.path_gene = ?
            GROUP  BY s.path_gene
        """
        cursor.execute(query, [gene_input])
        row = cursor.fetchone()

        if not row:
            return jsonify({"error": f"No sarcomere data found for gene: {gene_input}"})

        events   = ["Diagnosis", "ICD", "AFib", "Septal reduction", "Death", "Stroke", "OOHCA"]
        ages_raw = [row[2], row[3], row[4], row[5], row[6], row[7], row[8]]
        events_clean = [e for e, a in zip(events, ages_raw) if a is not None]
        ages_clean   = [float(a) for a in ages_raw if a is not None]

        plot_url = None
        if events_clean:
            fig, ax = plt.subplots(figsize=(8, 4))
            ax.bar(events_clean, ages_clean, color="#E07B54",
                   edgecolor="#9A4A2A", linewidth=0.8)
            ax.set_xlabel("Clinical event", fontsize=11)
            ax.set_ylabel("Mean age (years)", fontsize=11)
            ax.set_title(f"Mean age at clinical events — {gene_input}", fontsize=12)
            plt.xticks(rotation=25, ha="right")
            plt.tight_layout()
            plot_url = _save_plot(fig, "events_plot.png")

        return jsonify({
            "gene":            row[0],
            "n_patients":      row[1],
            "mean_dx_age":     float(row[2]) if row[2] is not None else None,
            "mean_icd_age":    float(row[3]) if row[3] is not None else None,
            "mean_afib_age":   float(row[4]) if row[4] is not None else None,
            "mean_septal_age": float(row[5]) if row[5] is not None else None,
            "mean_death_age":  float(row[6]) if row[6] is not None else None,
            "mean_stroke_age": float(row[7]) if row[7] is not None else None,
            "mean_oohca_age":  float(row[8]) if row[8] is not None else None,
            "plot_url":        plot_url,
        })

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"})
    finally:
        if cursor: cursor.close()
        if conn:   conn.close()


# ── QUERY 3: Tissue bank + CMR cross-reference ────────────────────────────────
# GET  /query/tissue        → render empty form
# POST /query/tissue/data   → return JSON

def tissue_page():
    return render_template("query_tissue.html",
                           results=None, error=None,
                           sample_input="", lge_input="",
                           lge_options=["Yes", "No"])


def tissue_data():
    sample_input = request.form.get("sample_type", "").strip()
    lge_input    = request.form.get("lge", "").strip()

    conn = cursor = None
    try:
        conn, cursor = get_connection()

        query = """
            SELECT b.genetic_id,
                   b.clin_id,
                   t.cardiomyopathy,
                   t.tissue_sample,
                   t.blood_sample,
                   t.dna_from_blood,
                   c.cmr_lge_present,
                   c.cmr_lv_mass_index,
                   c.cmr_lv_max
            FROM   id_bridge b
            JOIN   tissue_bank t  ON b.genetic_id = t.genetic_id
            JOIN   cmr_tte c      ON b.clin_id    = c.clin_id
            WHERE  c.cmr_lge_present IS NOT NULL
        """
        params = []

        if sample_input == "tissue":
            query += " AND t.tissue_sample = 1"
        elif sample_input == "blood":
            query += " AND t.blood_sample = 1"
        elif sample_input == "dna":
            query += " AND t.dna_from_blood = 1"

        if lge_input:
            query += " AND c.cmr_lge_present = ?"
            params.append(lge_input)

        query += " ORDER BY b.genetic_id"

        cursor.execute(query, params)
        rows = cursor.fetchall()

        if not rows:
            return jsonify({"error": "No results found for those filters."})

        records = [
            {
                "genetic_id":        r[0],
                "clin_id":           r[1],
                "cardiomyopathy":    r[2],
                "tissue_sample":     bool(r[3]),
                "blood_sample":      bool(r[4]),
                "dna_from_blood":    bool(r[5]),
                "cmr_lge_present":   r[6],
                "cmr_lv_mass_index": float(r[7]) if r[7] is not None else None,
                "cmr_lv_max":        float(r[8]) if r[8] is not None else None,
            }
            for r in rows
        ]

        # Pie chart: LGE present vs absent
        plot_url = None
        lge_yes = sum(1 for r in rows if r[6] == "Yes")
        lge_no  = sum(1 for r in rows if r[6] == "No")

        if lge_yes + lge_no > 0:
            fig, ax = plt.subplots(figsize=(5, 5))
            ax.pie(
                [lge_yes, lge_no],
                labels=["LGE present", "LGE absent"],
                colors=["#E07B54", "#4A90D9"],
                autopct="%1.1f%%",
                startangle=90,
                wedgeprops={"edgecolor": "white", "linewidth": 1.5},
            )
            ax.set_title("LGE status in tissue bank + CMR cohort", fontsize=12)
            plt.tight_layout()
            plot_url = _save_plot(fig, "tissue_plot.png")

        return jsonify({"results": records, "plot_url": plot_url})

    except sqlite3.Error as e:
        return jsonify({"error": f"Database error: {e}"})
    finally:
        if cursor: cursor.close()
        if conn:   conn.close()


# ── QUERY 4: FHOD3 genotype analysis ─────────────────────────────────────────
# GET + POST /query/fhod3  → server-side render (not AJAX)
# Based on Huggins et al. 2013, Circulation — FHOD3 variants in HCM.

def fhod3_query():
    results   = None
    error     = None
    snp_input = ""
    plot_path = None

    if request.method == "POST":
        snp_input = request.form.get("snp", "").strip()

        if not snp_input:
            error = "Please select a FHOD3 SNP."
        elif snp_input not in VALID_SNPS:
            error = "Invalid SNP selection."
        else:
            conn = cursor = None
            try:
                conn, cursor = get_connection()

                # Column name validated against VALID_SNPS above — safe to interpolate.
                query = f"""
                    SELECT {snp_input}               AS genotype,
                           COUNT(*)                  AS n_patients,
                           AVG(age_at_diagnosis)     AS mean_dx_age,
                           AVG(icd_age)              AS mean_icd_age,
                           AVG(afib_age)             AS mean_afib_age,
                           AVG(septal_reduction_age) AS mean_septal_age,
                           AVG(death_age)            AS mean_death_age,
                           AVG(stroke_age)           AS mean_stroke_age,
                           AVG(oohca_age)            AS mean_oohca_age
                    FROM   sarcomere_fhod3
                    WHERE  {snp_input} IS NOT NULL
                    GROUP  BY {snp_input}
                    ORDER  BY n_patients DESC
                """
                cursor.execute(query)
                results = cursor.fetchall()

                if results:
                    events    = ["Diagnosis", "ICD", "AFib", "Septal reduction",
                                 "Death", "Stroke", "OOHCA"]
                    genotypes = [row[0] for row in results]
                    data = {
                        row[0]: [float(row[i]) if row[i] is not None else 0
                                 for i in range(2, 9)]
                        for row in results
                    }
                    colors = ["#1A9AE4", "#E07B54", "#2ECC71"]

                    x     = np.arange(len(events))
                    n     = len(genotypes)
                    width = 0.7 / n

                    fig, ax = plt.subplots(figsize=(10, 5))
                    for i, geno in enumerate(genotypes):
                        offset = (i - n / 2 + 0.5) * width
                        ax.bar(x + offset, data[geno], width,
                               label=f"{snp_input} = {geno}",
                               color=colors[i % len(colors)],
                               edgecolor="white", linewidth=0.5)

                    ax.set_xlabel("Clinical event", fontsize=11)
                    ax.set_ylabel("Mean age (years)", fontsize=11)
                    ax.set_title(f"Mean age at clinical events by {snp_input} genotype",
                                 fontsize=12)
                    ax.set_xticks(x)
                    ax.set_xticklabels(events, rotation=25, ha="right")
                    ax.legend(fontsize=9)
                    plt.tight_layout()
                    plot_path = _save_plot(fig, "fhod3_plot.png")

                elif not error:
                    error = f"No data found for {snp_input}."

            except sqlite3.Error as e:
                error = f"Database error: {e}"
            finally:
                if cursor: cursor.close()
                if conn:   conn.close()

    return render_template("query_fhod3.html",
                           results=results,
                           error=error,
                           snp_input=snp_input,
                           snp_options=SNP_OPTIONS,
                           plot_path=plot_path)
