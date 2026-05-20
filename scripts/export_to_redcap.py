#!/usr/bin/env python3
"""
scripts/export_to_redcap.py

Exports the HCM SQLite database into REDCap-compatible files.

Output (written to redcap_output/ by default):
  data_dictionary.csv          Upload to REDCap to define the project structure.
  01_patient_ids.csv           Import first — creates all records.
  02_sarcomere_fhod3.csv       Standard instrument (one row per patient).
  03_tissue_bank.csv           Standard instrument (one row per patient).
  04_cmr_tte.csv               Standard instrument (one row per patient).
  05_genetic_variants.csv      Repeating instrument (multiple rows per patient).
  06_tissue_bank_echo.csv      Repeating instrument (multiple rows per patient).

Usage:
    python3 scripts/export_to_redcap.py
    python3 scripts/export_to_redcap.py --db /path/to/Team2.db --out /path/to/output

Import order in REDCap:
    1. Project Setup → upload data_dictionary.csv
    2. Data Import Tool → upload 01 through 06 in order
"""

import argparse
import csv
import os
import sqlite3
import sys
from pathlib import Path

HERE         = Path(__file__).resolve().parent
PROJECT_ROOT = HERE.parent
DEFAULT_DB   = PROJECT_ROOT / "Team2.db"
DEFAULT_OUT  = PROJECT_ROOT / "redcap_output"


# ── Value-mapping tables ──────────────────────────────────────────────────────
# REDCap radio/dropdown fields store numeric codes, not the raw text labels.
# These dicts translate source database values → REDCap codes.

# Clean values map directly to radio codes.
# Dirty variants (typos, truncations, known misfiled entries) are resolved here
# so the export is as complete as possible. Unresolvable values are exported as
# empty and written to a warnings file for the PI to review.
CLINVAR_MAP = {
    # Canonical values
    "Pathogenic":                   "1",
    "Likely Pathogenic":            "2",
    "Pathogenic/Likely Pathogenic": "3",
    "Uncertain Significance":       "4",
    "Conflicting":                  "5",
    "Not Found":                    "6",
    "Not Applicable":               "7",
    "Benign":                       "8",
    # Typos / truncations found in this dataset
    "Conflicitng":                  "5",   # typo
    "Conflictin":                   "5",   # typo
    "Not found":                    "6",   # case mismatch
    "Uncertain":                    "4",   # truncated
    "Uncertain Significa":          "4",   # truncated
    "Pathogenic&_other":            "1",   # mapped to Pathogenic; review manually
    # Values that cannot be mapped are left empty and flagged in warnings.csv:
    # "MT-ND5 L12L" — appears to be a variant name filed in the wrong column
    # "MT-ND5 Thr449Ala" — same
}

GENE_MAP = {
    "MYH7":   "1",  "MYBPC3": "2",  "TNNT2":  "3",
    "TNNI3":  "4",  "MYL2":   "5",  "TTN":    "6",
    "PLN":    "7",  "CSRP3":  "8",  "PTPN11": "9",
    "PKP2":   "10", "DSP":    "11",
}

# Per-SNP genotype maps — alleles differ between loci.
# Values confirmed from SELECT DISTINCT on Team2.db.
SNP_MAP_rs2303510   = {"AA": "1", "AG": "2", "GG": "3"}
SNP_MAP_rs2848901   = {"CC": "1", "TC": "2", "TT": "3"}
SNP_MAP_rs144071785 = {"C":  "1", "CAG": "2"}
SNP_MAP_rs151313792 = {"AG": "1", "GG":  "2"}

# cmr_lge_present is stored as text "Yes"/"No"; REDCap yesno stores 1/0
LGE_MAP = {"Yes": "1", "No": "0"}


_warnings = []  # [(field, raw_value, record_id)]


def remap(value, mapping, field="", record_id=""):
    """
    Apply a mapping dict. Unmapped non-empty values are exported as empty
    and recorded in _warnings for the PI to review.
    """
    if value is None or value == "":
        return ""
    v = str(value).strip()
    if v in mapping:
        return mapping[v]
    _warnings.append((field, v, record_id))
    return ""


def fmt(value):
    """Convert None → empty string for CSV output."""
    return "" if value is None else value


# ── Data dictionary definition ────────────────────────────────────────────────

DD_HEADER = [
    "Variable / Field Name",
    "Form Name",
    "Section Header",
    "Field Type",
    "Field Label",
    "Choices, Calculations, OR Slider Labels",
    "Field Note",
    "Text Validation Type OR Show Slider Number",
    "Text Validation Min",
    "Text Validation Max",
    "Identifier?",
    "Branching Logic (Show field only if...)",
    "Required Field?",
    "Custom Alignment",
    "Question Number (surveys only)",
    "Matrix Group Name",
    "Matrix Ranking?",
    "Field Annotation",
]

def f(name, form, label, ftype="text", choices="", note="", validation="",
      vmin="", vmax="", identifier="", required="", annotation="", section=""):
    return {
        "Variable / Field Name": name,
        "Form Name": form,
        "Section Header": section,
        "Field Type": ftype,
        "Field Label": label,
        "Choices, Calculations, OR Slider Labels": choices,
        "Field Note": note,
        "Text Validation Type OR Show Slider Number": validation,
        "Text Validation Min": vmin,
        "Text Validation Max": vmax,
        "Identifier?": identifier,
        "Branching Logic (Show field only if...)": "",
        "Required Field?": required,
        "Custom Alignment": "",
        "Question Number (surveys only)": "",
        "Matrix Group Name": "",
        "Matrix Ranking?": "",
        "Field Annotation": annotation,
    }


_CLINVAR_C = ("1, Pathogenic | 2, Likely Pathogenic | 3, Pathogenic/Likely Pathogenic"
              " | 4, Uncertain Significance | 5, Conflicting | 6, Not Found"
              " | 7, Not Applicable | 8, Benign")
_GENE_C    = ("1, MYH7 | 2, MYBPC3 | 3, TNNT2 | 4, TNNI3 | 5, MYL2 | 6, TTN"
              " | 7, PLN | 8, CSRP3 | 9, PTPN11 | 10, PKP2 | 11, DSP")
_SNP_C_rs2303510   = "1, AA | 2, AG | 3, GG"
_SNP_C_rs2848901   = "1, CC | 2, TC | 3, TT"
_SNP_C_rs144071785 = "1, C | 2, CAG"
_SNP_C_rs151313792 = "1, AG | 2, GG"

DATA_DICTIONARY = [
    # ── patient_ids ──────────────────────────────────────────────────────────
    f("record_id", "patient_ids", "Genetic ID",
      required="y", validation="integer",
      note="Primary record identifier — matches genetic_id in source database"),
    f("clin_id", "patient_ids", "Clinical ID (MRN)",
      validation="integer", identifier="y",
      note="Medical record number — PHI, handle per your IRB protocol"),

    # ── sarcomere_fhod3 ──────────────────────────────────────────────────────
    f("sarcomere_hcm", "sarcomere_fhod3", "Sarcomere-positive HCM", "yesno"),
    f("path_gene",     "sarcomere_fhod3", "Pathogenic sarcomere gene", "radio",
      choices=_GENE_C,
      note="Select the gene carrying the pathogenic variant"),

    f("age_at_diagnosis",      "sarcomere_fhod3", "Age at HCM diagnosis (years)",          "text", validation="number", vmin="0", vmax="120", section="Clinical history"),
    f("age_at_first_visit",    "sarcomere_fhod3", "Age at first visit (years)",             "text", validation="number", vmin="0", vmax="120"),
    f("youngest_event_age",    "sarcomere_fhod3", "Age at earliest clinical event (years)", "text", validation="number", vmin="0", vmax="120"),
    f("icd_age",               "sarcomere_fhod3", "Age at ICD implant (years)",             "text", validation="number", vmin="0", vmax="120", section="Clinical events"),
    f("afib_age",              "sarcomere_fhod3", "Age at AFib onset (years)",              "text", validation="number", vmin="0", vmax="120"),
    f("septal_reduction_age",  "sarcomere_fhod3", "Age at septal reduction (years)",        "text", validation="number", vmin="0", vmax="120"),
    f("stroke_age",            "sarcomere_fhod3", "Age at stroke (years)",                  "text", validation="number", vmin="0", vmax="120"),
    f("oohca_age",             "sarcomere_fhod3", "Age at OOHCA (years)",                   "text", validation="number", vmin="0", vmax="120"),
    f("death_age",             "sarcomere_fhod3", "Age at death (years)",                   "text", validation="number", vmin="0", vmax="120"),
    f("afib_ablation_age",     "sarcomere_fhod3", "Age at AFib ablation (years)",           "text", validation="number", vmin="0", vmax="120"),
    f("oht_or_list_age",       "sarcomere_fhod3", "Age at transplant listing (years)",      "text", validation="number", vmin="0", vmax="120"),
    f("age_progress_nyha3_4",  "sarcomere_fhod3", "Age at NYHA III/IV progression (years)", "text", validation="number", vmin="0", vmax="120"),
    f("hf_composite",          "sarcomere_fhod3", "Heart failure composite age",            "text", validation="number", vmin="0", vmax="120"),
    f("death_ooca_composite",  "sarcomere_fhod3", "Death/OOHCA composite age",             "text", validation="number", vmin="0", vmax="120"),

    f("snp_rs2303510",   "sarcomere_fhod3", "FHOD3 rs2303510 genotype",   "radio", choices=_SNP_C_rs2303510,   section="FHOD3 SNPs",
      note="Primary HCM-associated variant — Huggins et al. 2013, Circulation"),
    f("snp_rs2848901",   "sarcomere_fhod3", "FHOD3 rs2848901 genotype",   "radio", choices=_SNP_C_rs2848901),
    f("snp_rs144071785", "sarcomere_fhod3", "FHOD3 rs144071785 genotype", "radio", choices=_SNP_C_rs144071785),
    f("snp_rs151313792", "sarcomere_fhod3", "FHOD3 rs151313792 genotype", "radio", choices=_SNP_C_rs151313792),

    f("vep_symbol",           "sarcomere_fhod3", "VEP gene symbol",       "text", section="VEP annotation"),
    f("vep_protein_position", "sarcomere_fhod3", "VEP protein position",  "text", validation="number"),
    f("vep_amino_acids",      "sarcomere_fhod3", "VEP amino acids",       "text"),

    # ── tissue_bank ──────────────────────────────────────────────────────────
    f("cardiomyopathy", "tissue_bank", "Cardiomyopathy diagnosis code", "radio",
      choices="0, Code 0 | 1, Code 1 | 2, Code 2 | 3, Code 3 | 4, Code 4 | 5, Code 5 | 6, Code 6",
      annotation="ACTION REQUIRED: update choice labels to match your coding scheme before importing"),
    f("gender", "tissue_bank", "Sex", "radio",
      choices="0, Female | 1, Male",
      annotation="ACTION REQUIRED: verify 0=Female, 1=Male matches your source data before importing"),

    f("arrhythmia",       "tissue_bank", "Arrhythmia",                              "yesno", section="Comorbidities"),
    f("valvular_disease", "tissue_bank", "Valvular disease",                        "yesno"),
    f("blood_pressure",   "tissue_bank", "Hypertension",                            "yesno"),
    f("blood_vessel",     "tissue_bank", "Blood vessel disease",                    "yesno"),
    f("cardio_onc",       "tissue_bank", "Cardio-oncology",                         "yesno"),
    f("cardiac_cath",     "tissue_bank", "Cardiac catheterization",                 "yesno"),
    f("cardiac_cath_at_blood_collect", "tissue_bank",
      "Cardiac catheterization at blood collection",                                "yesno"),

    f("tissue_collection",       "tissue_bank", "Tissue collection",                "yesno", section="Biospecimens"),
    f("blood_collection",        "tissue_bank", "Blood collection",                 "yesno"),
    f("tissue_powder",           "tissue_bank", "Tissue powder",                    "yesno"),
    f("tissue_sample",           "tissue_bank", "Tissue sample",                    "yesno"),
    f("blood_sample",            "tissue_bank", "Blood sample",                     "yesno"),
    f("dna_from_blood",          "tissue_bank", "DNA from blood",                   "yesno"),
    f("preop_blood",             "tissue_bank", "Pre-op blood",                     "yesno"),
    f("postop_blood",            "tissue_bank", "Post-op blood",                    "yesno"),
    f("paraffin_block",          "tissue_bank", "Paraffin block",                   "yesno"),
    f("reconsent",               "tissue_bank", "Re-consent obtained",              "yesno"),
    f("patient_copy_received",   "tissue_bank", "Patient copy received",            "yesno"),
    f("pathology_sample_number", "tissue_bank", "Pathology sample number",          "text"),

    # ── cmr_tte ──────────────────────────────────────────────────────────────
    f("tte_location_max_thickness",      "cmr_tte", "TTE: location of max wall thickness",    "text", section="TTE measurements"),
    f("tte_max_wall_thickness_mm",       "cmr_tte", "TTE: max wall thickness (mm)",           "text", validation="number", vmin="0"),
    f("tte_lvot_gradient_mmhg",          "cmr_tte", "TTE: LVOT gradient (mmHg)",              "text", validation="number", vmin="0"),
    f("tte_sam",                         "cmr_tte", "TTE: systolic anterior motion (SAM)",    "text"),
    f("tte_lvot_gradient_valsalva",      "cmr_tte", "TTE: LVOT gradient with Valsalva",       "text", validation="number", vmin="0"),
    f("tte_mid_cav_obstruction_gradient","cmr_tte", "TTE: mid-cavity obstruction gradient",   "text", validation="number", vmin="0"),
    f("tte_la_size_mm",                  "cmr_tte", "TTE: left atrial size (mm)",             "text", validation="number", vmin="0"),
    f("tte_mitral_regurgitation",        "cmr_tte", "TTE: mitral regurgitation grade",        "text", validation="number"),
    f("tte_lvedd_mm",                    "cmr_tte", "TTE: LV end-diastolic diameter (mm)",    "text", validation="number", vmin="0"),
    f("tte_lvesd_mm",                    "cmr_tte", "TTE: LV end-systolic diameter (mm)",     "text", validation="number", vmin="0"),
    f("tte_rvsp",                        "cmr_tte", "TTE: RV systolic pressure",              "text"),
    f("apical_hcm",                      "cmr_tte", "Apical HCM",                            "yesno"),
    f("severe_aortic_stenosis",          "cmr_tte", "Severe aortic stenosis",                "text"),
    f("tte_post_ex_lvot_obstruction",    "cmr_tte", "TTE: post-exercise LVOT gradient",      "text", validation="number", vmin="0"),
    f("tte_post_ex_mitral_regurg",       "cmr_tte", "TTE: post-exercise mitral regurgitation","text", validation="number"),
    f("tte_post_ex_mid_cav_obstruction", "cmr_tte", "TTE: post-exercise mid-cav obstruction","text", validation="number", vmin="0"),

    f("cmr_location_max_wall_thickness", "cmr_tte", "CMR: location of max wall thickness",   "text", section="CMR measurements"),
    f("cmr_lv_mass_index",               "cmr_tte", "CMR: LV mass index (g/m²)",             "text", validation="number", vmin="0"),
    f("cmr_lv_max",                      "cmr_tte", "CMR: max LV wall thickness (mm)",        "text", validation="number", vmin="0"),
    f("cmr_ls_size",                     "cmr_tte", "CMR: LS size",                           "text", validation="number"),
    f("cmr_lved_volume",                 "cmr_tte", "CMR: LV end-diastolic volume (mL)",      "text", validation="number", vmin="0"),
    f("cmr_lv_stroke_volume",            "cmr_tte", "CMR: LV stroke volume (mL)",             "text", validation="number", vmin="0"),
    f("cmr_lves_volume",                 "cmr_tte", "CMR: LV end-systolic volume (mL)",       "text", validation="number", vmin="0"),
    f("cmr_rved_volume",                 "cmr_tte", "CMR: RV end-diastolic volume (mL)",      "text", validation="number", vmin="0"),
    f("cmr_rves_volume",                 "cmr_tte", "CMR: RV end-systolic volume (mL)",       "text", validation="number", vmin="0"),
    f("cmr_lge_present",                 "cmr_tte", "CMR: LGE present",                      "yesno",
      note="Source stores 'Yes'/'No'; exported as 1=Yes, 0=No"),

    # ── genetic_variants (repeating) ─────────────────────────────────────────
    f("variant_number",       "genetic_variants", "Variant number",                        "text", validation="integer", vmin="1"),
    f("variant_name",         "genetic_variants", "Variant name",                          "text",
      note="e.g. MYH7 Arg663His"),
    f("clinvar_adj",          "genetic_variants", "ClinVar classification (adjusted)",     "radio", choices=_CLINVAR_C),
    f("genedx_status",        "genetic_variants", "GeneDx interpretation",                 "text"),
    f("final_interp",         "genetic_variants", "Final clinical interpretation",         "text"),
    f("single_cell_myectomy", "genetic_variants", "Single-cell myectomy",                  "text"),
    f("somascan",             "genetic_variants", "SomaScan",                              "text"),
    f("wgs",                  "genetic_variants", "Whole genome sequencing",               "text"),
    f("variant_comments",     "genetic_variants", "Comments",                              "notes"),

    # ── tissue_bank_echo (repeating) ─────────────────────────────────────────
    f("lv_ef",              "tissue_bank_echo", "LV ejection fraction (%)",              "text", validation="number", vmin="0", vmax="100"),
    f("max_wall_thickness", "tissue_bank_echo", "Max wall thickness (mm)",               "text", validation="number", vmin="0"),
    f("ivsd",               "tissue_bank_echo", "IVS diastolic (cm)",                   "text", validation="number", vmin="0"),
    f("lvidd",              "tissue_bank_echo", "LV internal diameter diastolic (cm)",   "text", validation="number", vmin="0"),
    f("lvids",              "tissue_bank_echo", "LV internal diameter systolic (cm)",    "text", validation="number", vmin="0"),
    f("lvpw",               "tissue_bank_echo", "LV posterior wall (cm)",               "text", validation="number", vmin="0"),
    f("la_dimension",       "tissue_bank_echo", "LA dimension (mm)",                     "text", validation="number", vmin="0"),
    f("rest_gradient_mmhg", "tissue_bank_echo", "Resting LVOT gradient (mmHg)",         "text", validation="number", vmin="0"),
    f("resting_pressure_gradient",  "tissue_bank_echo", "Resting pressure gradient present",  "yesno"),
    f("valsalva_gradient_mmhg",     "tissue_bank_echo", "Valsalva LVOT gradient (mmHg)",     "text", validation="number", vmin="0"),
    f("valsalva_pressure_gradient", "tissue_bank_echo", "Valsalva pressure gradient present", "yesno"),
    f("exercise_gradient_mmhg",     "tissue_bank_echo", "Exercise LVOT gradient (mmHg)",     "text", validation="number", vmin="0"),
    f("exercise_pressure_gradient", "tissue_bank_echo", "Exercise pressure gradient present", "yesno"),
    f("preop_myectomy",     "tissue_bank_echo", "Pre-op myectomy echo",                 "yesno"),
    f("postop_myectomy",    "tissue_bank_echo", "Post-op myectomy echo",                "yesno"),
    f("sam",                "tissue_bank_echo", "Systolic anterior motion (SAM)",       "yesno"),
    f("sam_with_contact",   "tissue_bank_echo", "SAM with contact",                     "yesno"),
    f("lvot_diam",          "tissue_bank_echo", "LVOT diameter (cm)",                   "text", validation="number", vmin="0"),
    f("ao_root_diameter",   "tissue_bank_echo", "Aortic root diameter (cm)",            "text", validation="number", vmin="0"),
    f("edv_mod_sp4",        "tissue_bank_echo", "EDV mod biplane SP4 (mL)",             "text", validation="number", vmin="0"),
    f("esv_mod_sp4",        "tissue_bank_echo", "ESV mod biplane SP4 (mL)",             "text", validation="number", vmin="0"),
    f("sv_mod_sp4",         "tissue_bank_echo", "SV mod biplane SP4 (mL)",              "text", validation="number", vmin="0"),
    f("aortic_hr",          "tissue_bank_echo", "Aortic heart rate",                    "text", validation="number", vmin="0"),
    f("ascending_aorta_diam","tissue_bank_echo","Ascending aorta diameter (cm)",        "text", validation="number", vmin="0"),
    f("rvsp",               "tissue_bank_echo", "RV systolic pressure (mmHg)",          "text", validation="number", vmin="0"),
    f("tr_velocity",        "tissue_bank_echo", "TR velocity (m/s)",                    "text", validation="number", vmin="0"),
    f("coarctation_of_aorta",      "tissue_bank_echo", "Coarctation of aorta",         "yesno"),
    f("other_congenital_defect",   "tissue_bank_echo", "Other congenital defect",       "yesno"),
    f("echo_discussion",           "tissue_bank_echo", "Echo discussion/notes",         "notes"),
]


# ── Export helpers ────────────────────────────────────────────────────────────

def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return len(rows)


def export_data_dictionary(out_dir):
    path = out_dir / "data_dictionary.csv"
    rows = [[entry[col] for col in DD_HEADER] for entry in DATA_DICTIONARY]
    write_csv(path, DD_HEADER, rows)
    print(f"  data_dictionary.csv     {len(rows):>5} fields defined")


# ── Per-instrument exports ────────────────────────────────────────────────────

def export_patient_ids(conn, out_dir):
    cur = conn.cursor()
    cur.execute("SELECT genetic_id, clin_id FROM id_bridge ORDER BY genetic_id")
    rows = [[fmt(r[0]), fmt(r[1])] for r in cur.fetchall()]
    n = write_csv(out_dir / "01_patient_ids.csv", ["record_id", "clin_id"], rows)
    print(f"  01_patient_ids.csv      {n:>5} records")


def export_sarcomere_fhod3(conn, out_dir):
    cur = conn.cursor()
    cur.execute("""
        SELECT genetic_id,
               sarcomere_hcm, path_gene,
               age_at_diagnosis, age_at_first_visit, youngest_event_age,
               icd_age, afib_age, septal_reduction_age, stroke_age,
               oohca_age, death_age, afib_ablation_age, oht_or_list_age,
               age_progress_nyha3_4, hf_composite, death_ooca_composite,
               rs2303510, rs2848901, rs144071785, rs151313792,
               vep_symbol, vep_protein_position, vep_amino_acids
        FROM sarcomere_fhod3
        ORDER BY genetic_id
    """)
    header = [
        "record_id",
        "sarcomere_hcm", "path_gene",
        "age_at_diagnosis", "age_at_first_visit", "youngest_event_age",
        "icd_age", "afib_age", "septal_reduction_age", "stroke_age",
        "oohca_age", "death_age", "afib_ablation_age", "oht_or_list_age",
        "age_progress_nyha3_4", "hf_composite", "death_ooca_composite",
        "snp_rs2303510", "snp_rs2848901", "snp_rs144071785", "snp_rs151313792",
        "vep_symbol", "vep_protein_position", "vep_amino_acids",
    ]
    rows = []
    for r in cur.fetchall():
        pid = r[0]
        rows.append([
            fmt(pid),                                                                        # record_id
            fmt(r[1]),                                                                       # sarcomere_hcm (0/1 → yesno, pass through)
            remap(r[2],  GENE_MAP,           "path_gene",      pid),                        # path_gene → code
            *[fmt(v) for v in r[3:17]],                                                     # age fields (pass through)
            remap(r[17], SNP_MAP_rs2303510,  "snp_rs2303510",  pid),
            remap(r[18], SNP_MAP_rs2848901,  "snp_rs2848901",  pid),
            remap(r[19], SNP_MAP_rs144071785,"snp_rs144071785",pid),
            remap(r[20], SNP_MAP_rs151313792,"snp_rs151313792",pid),
            *[fmt(v) for v in r[21:]],                                                      # vep fields
        ])
    n = write_csv(out_dir / "02_sarcomere_fhod3.csv", header, rows)
    print(f"  02_sarcomere_fhod3.csv  {n:>5} records")


def export_tissue_bank(conn, out_dir):
    cur = conn.cursor()
    cur.execute("""
        SELECT genetic_id,
               cardiomyopathy, gender,
               arrhythmia, valvular_disease, blood_pressure, blood_vessel,
               cardio_onc, cardiac_cath, cardiac_cath_at_blood_collect,
               tissue_collection, blood_collection, tissue_powder,
               tissue_sample, blood_sample, dna_from_blood,
               preop_blood, postop_blood, paraffin_block,
               reconsent, patient_copy_received, pathology_sample_number
        FROM tissue_bank
        ORDER BY genetic_id
    """)
    header = [
        "record_id",
        "cardiomyopathy", "gender",
        "arrhythmia", "valvular_disease", "blood_pressure", "blood_vessel",
        "cardio_onc", "cardiac_cath", "cardiac_cath_at_blood_collect",
        "tissue_collection", "blood_collection", "tissue_powder",
        "tissue_sample", "blood_sample", "dna_from_blood",
        "preop_blood", "postop_blood", "paraffin_block",
        "reconsent", "patient_copy_received", "pathology_sample_number",
    ]
    rows = [[fmt(v) for v in r] for r in cur.fetchall()]
    n = write_csv(out_dir / "03_tissue_bank.csv", header, rows)
    print(f"  03_tissue_bank.csv      {n:>5} records")


def export_cmr_tte(conn, out_dir):
    """
    Export one CMR/TTE row per patient. If a patient has multiple CMR records,
    the most recent one (highest record_id) is used and a warning is printed.
    """
    cur = conn.cursor()

    # Detect duplicates
    cur.execute("""
        SELECT clin_id, COUNT(*) as n
        FROM cmr_tte
        GROUP BY clin_id
        HAVING n > 1
    """)
    dupes = cur.fetchall()
    if dupes:
        print(f"  WARNING: {len(dupes)} patient(s) have multiple CMR records.")
        print("           Only the most recent record per patient will be exported.")
        print("           See docs/REDCAP_IMPORT.md for how to handle this.")

    cur.execute("""
        SELECT i.genetic_id,
               c.tte_location_max_thickness, c.tte_max_wall_thickness_mm,
               c.tte_lvot_gradient_mmhg, c.tte_sam, c.tte_lvot_gradient_valsalva,
               c.tte_mid_cav_obstruction_gradient, c.tte_la_size_mm,
               c.tte_mitral_regurgitation, c.tte_lvedd_mm, c.tte_lvesd_mm,
               c.tte_rvsp, c.apical_hcm, c.severe_aortic_stenosis,
               c.tte_post_ex_lvot_obstruction, c.tte_post_ex_mitral_regurg,
               c.tte_post_ex_mid_cav_obstruction,
               c.cmr_location_max_wall_thickness, c.cmr_lv_mass_index,
               c.cmr_lv_max, c.cmr_ls_size, c.cmr_lved_volume,
               c.cmr_lv_stroke_volume, c.cmr_lves_volume,
               c.cmr_rved_volume, c.cmr_rves_volume, c.cmr_lge_present
        FROM id_bridge i
        JOIN (
            SELECT * FROM cmr_tte
            WHERE record_id IN (
                SELECT MAX(record_id) FROM cmr_tte GROUP BY clin_id
            )
        ) c ON i.clin_id = c.clin_id
        WHERE i.clin_id IS NOT NULL
        ORDER BY i.genetic_id
    """)
    header = [
        "record_id",
        "tte_location_max_thickness", "tte_max_wall_thickness_mm",
        "tte_lvot_gradient_mmhg", "tte_sam", "tte_lvot_gradient_valsalva",
        "tte_mid_cav_obstruction_gradient", "tte_la_size_mm",
        "tte_mitral_regurgitation", "tte_lvedd_mm", "tte_lvesd_mm",
        "tte_rvsp", "apical_hcm", "severe_aortic_stenosis",
        "tte_post_ex_lvot_obstruction", "tte_post_ex_mitral_regurg",
        "tte_post_ex_mid_cav_obstruction",
        "cmr_location_max_wall_thickness", "cmr_lv_mass_index",
        "cmr_lv_max", "cmr_ls_size", "cmr_lved_volume",
        "cmr_lv_stroke_volume", "cmr_lves_volume",
        "cmr_rved_volume", "cmr_rves_volume", "cmr_lge_present",
    ]
    raw = cur.fetchall()
    rows = []
    for r in raw:
        row = [fmt(v) for v in r]
        row[-1] = remap(r[-1], LGE_MAP)    # cmr_lge_present: "Yes"→"1", "No"→"0"
        rows.append(row)

    n = write_csv(out_dir / "04_cmr_tte.csv", header, rows)
    print(f"  04_cmr_tte.csv          {n:>5} records")


def export_genetic_variants(conn, out_dir):
    """Repeating instrument: one row per variant per patient."""
    cur = conn.cursor()
    cur.execute("""
        SELECT genetic_id, variant_number, variant_name, clinvar_adj,
               genedx_status, final_interp, single_cell_myectomy,
               somascan, wgs, comments
        FROM genetic_variants
        ORDER BY genetic_id, variant_number, variant_id
    """)
    header = [
        "record_id", "redcap_repeat_instrument", "redcap_repeat_instance",
        "variant_number", "variant_name", "clinvar_adj",
        "genedx_status", "final_interp", "single_cell_myectomy",
        "somascan", "wgs", "variant_comments",
    ]

    instance_counts = {}
    rows = []
    for r in cur.fetchall():
        pid = r[0]
        instance_counts[pid] = instance_counts.get(pid, 0) + 1
        rows.append([
            fmt(pid),
            "genetic_variants",
            instance_counts[pid],
            fmt(r[1]),                    # variant_number
            fmt(r[2]),                    # variant_name
            remap(r[3], CLINVAR_MAP, "clinvar_adj", pid),  # clinvar_adj → code
            fmt(r[4]),                    # genedx_status
            fmt(r[5]),                    # final_interp
            fmt(r[6]),                    # single_cell_myectomy
            fmt(r[7]),                    # somascan
            fmt(r[8]),                    # wgs
            fmt(r[9]),                    # comments → variant_comments
        ])

    n = write_csv(out_dir / "05_genetic_variants.csv", header, rows)
    print(f"  05_genetic_variants.csv {n:>5} rows ({len(instance_counts)} patients)")


def export_warnings(out_dir):
    """Write unmapped values to warnings.csv for PI review."""
    if not _warnings:
        print("  warnings.csv            0 issues (all values mapped)")
        return
    path = out_dir / "warnings.csv"
    write_csv(path, ["field", "raw_value", "record_id"], _warnings)
    print(f"  warnings.csv            {len(_warnings):>5} unmapped value(s) — review before importing")


def export_echo(conn, out_dir):
    """Repeating instrument: one row per echo record per patient."""
    cur = conn.cursor()
    cur.execute("""
        SELECT genetic_id,
               lv_ef, max_wall_thickness, ivsd, lvidd, lvids, lvpw,
               la_dimension, rest_gradient_mmhg, resting_pressure_gradient,
               valsalva_gradient_mmhg, valsalva_pressure_gradient,
               exercise_gradient_mmhg, exercise_pressure_gradient,
               preop_myectomy, postop_myectomy, sam, sam_with_contact,
               lvot_diam, ao_root_diameter, edv_mod_sp4, esv_mod_sp4,
               sv_mod_sp4, aortic_hr, ascending_aorta_diam, rvsp,
               tr_velocity, coarctation_of_aorta, other_congenital_defect,
               discussion
        FROM tissue_bank_echo
        ORDER BY genetic_id, echo_id
    """)
    header = [
        "record_id", "redcap_repeat_instrument", "redcap_repeat_instance",
        "lv_ef", "max_wall_thickness", "ivsd", "lvidd", "lvids", "lvpw",
        "la_dimension", "rest_gradient_mmhg", "resting_pressure_gradient",
        "valsalva_gradient_mmhg", "valsalva_pressure_gradient",
        "exercise_gradient_mmhg", "exercise_pressure_gradient",
        "preop_myectomy", "postop_myectomy", "sam", "sam_with_contact",
        "lvot_diam", "ao_root_diameter", "edv_mod_sp4", "esv_mod_sp4",
        "sv_mod_sp4", "aortic_hr", "ascending_aorta_diam", "rvsp",
        "tr_velocity", "coarctation_of_aorta", "other_congenital_defect",
        "echo_discussion",
    ]

    instance_counts = {}
    rows = []
    for r in cur.fetchall():
        pid = r[0]
        instance_counts[pid] = instance_counts.get(pid, 0) + 1
        rows.append([fmt(pid), "tissue_bank_echo", instance_counts[pid],
                     *[fmt(v) for v in r[1:]]])

    n = write_csv(out_dir / "06_tissue_bank_echo.csv", header, rows)
    print(f"  06_tissue_bank_echo.csv {n:>5} rows ({len(instance_counts)} patients)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Export HCM SQLite database to REDCap-compatible CSV files."
    )
    parser.add_argument("--db",  default=str(DEFAULT_DB),  help="Path to SQLite database")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="Output directory")
    args = parser.parse_args()

    db_path  = Path(args.db)
    out_dir  = Path(args.out)

    if not db_path.exists():
        sys.exit(f"ERROR: database not found: {db_path}\n"
                 "Run scripts/seed_db.py first to create it.")

    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nDatabase  : {db_path}")
    print(f"Output dir: {out_dir}")
    print()

    conn = sqlite3.connect(db_path)

    print("Generating files...")
    export_data_dictionary(out_dir)
    export_patient_ids(conn, out_dir)
    export_sarcomere_fhod3(conn, out_dir)
    export_tissue_bank(conn, out_dir)
    export_cmr_tte(conn, out_dir)
    export_genetic_variants(conn, out_dir)
    export_echo(conn, out_dir)
    export_warnings(out_dir)

    conn.close()

    print()
    print("Done. Import files are in:", out_dir)
    print()
    print("Next steps:")
    print("  1. Open REDCap → your project → Project Setup → Data Dictionary")
    print("     Upload: data_dictionary.csv")
    print("  2. BEFORE importing data, review the two fields flagged")
    print("     'ACTION REQUIRED' in the data dictionary:")
    print("     - cardiomyopathy  (verify codes 0-6)")
    print("     - gender          (verify 0=Female, 1=Male)")
    print("  3. Data Import Tool → import 01 through 06 in order.")
    print("  See docs/REDCAP_IMPORT.md for full step-by-step instructions.")


if __name__ == "__main__":
    main()
