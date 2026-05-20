# Importing the HCM Database into REDCap

This guide walks you through setting up a REDCap project that mirrors the HCM Genetics Database, from creating the project to verifying the imported data.

---

## Before you start

**You will need:**
- A REDCap account with permission to create projects (contact your institution's REDCap administrator if you don't have this)
- The SQLite database file (`Team2.db`) on your local computer
- Python 3.10+ installed locally

**What you are importing:**

| Instrument | Type | Contents |
|---|---|---|
| Patient IDs | Standard | Genetic ID + clinical MRN |
| Sarcomere / FHOD3 | Standard | Sarcomere genotype, FHOD3 SNPs, clinical event ages |
| Tissue bank | Standard | Biospecimen inventory, comorbidities |
| CMR / TTE | Standard | Cardiac MRI and echocardiogram measurements from clinical records |
| Genetic variants | **Repeating** | One row per variant per patient |
| Tissue bank echo | **Repeating** | One row per echo visit per patient |

"Repeating" means a patient can have multiple rows for that instrument (e.g., two variants → two rows in REDCap). REDCap handles this automatically once the feature is enabled (Step 3 below).

---

## Step 1 — Generate the export files

On your local computer, from the project root:

```bash
python3 scripts/export_to_redcap.py
```

This reads `Team2.db` and writes the following files to a new `redcap_output/` folder:

```
redcap_output/
  data_dictionary.csv          ← defines the project structure (no patient data)
  01_patient_ids.csv           ← import first
  02_sarcomere_fhod3.csv
  03_tissue_bank.csv
  04_cmr_tte.csv
  05_genetic_variants.csv
  06_tissue_bank_echo.csv
```

> **Note:** `redcap_output/` contains patient data and is excluded from git by `.gitignore`. Do not share or upload these files to any service other than your institution's REDCap instance.

---

## Step 2 — Create a new REDCap project

1. Log in to REDCap at your institution.
2. Click **New Project** in the top menu.
3. Fill in:
   - **Project title:** HCM Genetics Database (or your preferred name)
   - **Project purpose:** Research
   - **Project type:** Classic
4. Click **Create Project**.

---

## Step 3 — Enable Repeating Instruments

This must be done **before** uploading the data dictionary.

1. In your new project, go to **Project Setup**.
2. Under *Main project settings*, find **"Use longitudinal data collection with defined events?"** — leave this **off**.
3. Find **"Use repeating instruments and/or events?"** → click **Enable**.
4. Click **Save Changes**.

---

## Step 4 — Upload the data dictionary

The data dictionary defines all forms (instruments) and fields in your project.

1. In Project Setup, click **Data Dictionary** in the left sidebar (or find the *Online Designer* section).
2. Click **Upload your data dictionary (CSV format)**.
3. Select `redcap_output/data_dictionary.csv`.
4. Click **Upload File** → then **Commit Changes**.

You should now see 6 instruments listed: *patient_ids*, *sarcomere_fhod3*, *tissue_bank*, *cmr_tte*, *genetic_variants*, *tissue_bank_echo*.

---

## Step 5 — Configure Repeating Instruments

After uploading the dictionary:

1. In Project Setup, click **Designate Instruments for Repeating**.
2. Mark **genetic_variants** as repeating.
3. Mark **tissue_bank_echo** as repeating.
4. Leave the other four instruments as non-repeating.
5. Click **Save**.

---

## Step 6 — Review and fix two fields before importing data

Two fields have generic placeholder values that **must be updated to match your source data** before you import:

### `cardiomyopathy` (in the *tissue_bank* instrument)

The source database stores this as an integer code (0–6). The data dictionary currently uses generic labels ("Code 0", "Code 1", etc.).

**What to do:**
1. In REDCap, open the **Online Designer** → *tissue_bank* instrument → click the pencil icon on `cardiomyopathy`.
2. Update the radio button choices to match your actual coding scheme, for example:
   ```
   0, HCM | 1, DCM | 2, ARVC | 3, RCM | 4, Other | 5, Unknown | 6, Normal
   ```
3. Save the field.

If you are unsure of the coding, check your original data collection protocol or contact the data originator.

### `gender` (in the *tissue_bank* instrument)

The data dictionary assumes **0 = Female, 1 = Male**. Verify this matches your source data.

**What to do:**
1. Open Online Designer → *tissue_bank* → pencil icon on `gender`.
2. Confirm or update the choices: `0, Female | 1, Male`.
3. Save.

---

## Step 7 — Import the data files

Import the files **in order**. Do not skip or rearrange them — later files depend on records created by earlier ones.

For each file:

1. In the left sidebar, click **Data Import Tool**.
2. Click **Choose File** and select the file.
3. Under *Import format*, select **REDCap CSV / REDCap-specific format**.
4. Leave *Action on existing records* as the default (**Update**).
5. Click **Upload File**.
6. Review the preview — check that column names match and row counts look right.
7. Click **Import Data**.
8. Note the number of records imported vs. any errors.

Repeat for each file:

| Order | File | Expected content |
|---|---|---|
| 1 | `01_patient_ids.csv` | One row per patient; creates all records |
| 2 | `02_sarcomere_fhod3.csv` | Sarcomere genotype + clinical event data |
| 3 | `03_tissue_bank.csv` | Biospecimen inventory |
| 4 | `04_cmr_tte.csv` | CMR + TTE measurements |
| 5 | `05_genetic_variants.csv` | Repeating: variants (multiple per patient) |
| 6 | `06_tissue_bank_echo.csv` | Repeating: echo visits (multiple per patient) |

> **Tip:** If an import fails partway through, use the **Logging** page in REDCap to see which records were and were not imported, then re-run just the failed file after fixing the issue.

---

## Step 8 — Verify the import

After all six files are imported, do a quick sanity check:

1. **Record count:** Go to **Record Status Dashboard**. The total number of records should match the number of rows in `01_patient_ids.csv`.

2. **Repeating instrument counts:** Open a patient record that you know has multiple variants (e.g., a patient with two genetic variants). You should see two rows in the *genetic_variants* instrument.

3. **Spot-check values:** Compare a few records between REDCap and the original database:
   ```bash
   sqlite3 Team2.db "SELECT * FROM genetic_variants WHERE genetic_id = 1001;"
   ```
   The values should match what you see in the corresponding REDCap record.

4. **Check radio fields:** Confirm that `path_gene`, `clinvar_adj`, and the SNP genotype fields display the correct labels (not raw codes). If you see numbers instead of text, the data dictionary choices may not match the imported codes.

---

## Troubleshooting

| Problem | Likely cause | Fix |
|---|---|---|
| "Field not found" on import | Column name in CSV doesn't match data dictionary | Re-run `export_to_redcap.py` after any dictionary changes |
| Radio fields show numbers, not labels | Choices in data dictionary don't match the exported codes | Update the dictionary field choices to match `CLINVAR_MAP`, `GENE_MAP`, `SNP_MAP` in the export script |
| Repeating rows not appearing | Repeating instruments not enabled/designated | Re-do Steps 3 and 5 |
| `cardiomyopathy` values all blank | Codes in source data don't match 0–6 range | Check the actual distinct values: `sqlite3 Team2.db "SELECT DISTINCT cardiomyopathy FROM tissue_bank;"` |
| CMR data missing for some patients | Patient has no `clin_id` in `id_bridge` | Expected — only patients with both a genetic ID and a clinical MRN have CMR data |
| Export script error: "database not found" | `Team2.db` not in project root | Pass the correct path: `--db /path/to/Team2.db` |

---

## Notes on sensitive data

- `clin_id` (the clinical MRN) is flagged as an **Identifier** in the data dictionary. REDCap will label it as PHI and exclude it from de-identified exports.
- All other fields use `genetic_id` as the record ID, which is a study-specific identifier, not a real MRN.
- Confirm with your IRB that importing this dataset into REDCap is covered by your protocol before proceeding.
- Do not share the `redcap_output/` CSV files via email, cloud storage, or any unencrypted channel.

---

## Re-importing after data updates

If the source database is updated (new patients or corrected values), re-run the export script and re-import. REDCap's Data Import Tool will **update** existing records and **add** new ones without duplicating data, as long as `record_id` values haven't changed.

```bash
python3 scripts/export_to_redcap.py
# Then re-import files 01–06 via the Data Import Tool
```
