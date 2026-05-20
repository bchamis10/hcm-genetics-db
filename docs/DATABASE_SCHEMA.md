# Database Schema Reference

The HCM Genetics Database uses SQLite. Six tables are linked through a central `id_bridge` table that maps genetic identifiers to clinical identifiers.

---

## Entity relationship overview

```
id_bridge ──────────────────── genetic_variants
    │                               (genetic_id FK)
    │
    ├───────────────────────── sarcomere_fhod3
    │                               (genetic_id FK)
    │
    ├───────────────────────── tissue_bank
    │                               (genetic_id FK)
    │
    ├───────────────────────── tissue_bank_echo
    │                               (genetic_id FK)
    │
    └─── (clin_id) ──────────── cmr_tte
                                    (clin_id FK)
```

**Important:** `tissue_bank` and `tissue_bank_echo` join on `genetic_id`. `cmr_tte` joins on `clin_id`. Both keys live in `id_bridge`, which is the only table that links the two identifier spaces.

---

## Tables

### `id_bridge`

Central linking table. Every patient in the genetic cohort has a `genetic_id`. Patients who also have clinical records have a `clin_id`.

| Column | Type | Notes |
|---|---|---|
| `genetic_id` | INTEGER | Primary key |
| `clin_id` | INTEGER | Clinical / MRN identifier; NULL if no clinical record |

---

### `genetic_variants`

One row per variant per patient (patients may have multiple variants).

| Column | Type | Notes |
|---|---|---|
| `variant_id` | INTEGER | Auto-increment primary key |
| `genetic_id` | INTEGER | FK → id_bridge |
| `variant_number` | INTEGER | Ordering within a patient |
| `variant_name` | TEXT | e.g. "MYH7 Arg663His" |
| `clinvar_adj` | TEXT | Adjusted ClinVar classification (see values below) |
| `genedx_status` | TEXT | GeneDx interpretation |
| `final_interp` | TEXT | Final clinical interpretation |
| `single_cell_myectomy` | TEXT | |
| `somascan` | TEXT | |
| `wgs` | TEXT | Whole genome sequencing flag |
| `comments` | TEXT | Free text |

**`clinvar_adj` values:** Pathogenic · Likely Pathogenic · Pathogenic/Likely Pathogenic · Uncertain Significance · Conflicting · Not Found · Not Applicable

---

### `sarcomere_fhod3`

One row per patient. Contains sarcomere genotype information, FHOD3 SNP genotypes, and ages at key clinical events.

| Column | Type | Notes |
|---|---|---|
| `genetic_id` | INTEGER | PK + FK → id_bridge |
| `rs144071785` | TEXT | FHOD3 SNP genotype |
| `rs2303510` | TEXT | FHOD3 SNP genotype (primary HCM-associated variant) |
| `rs2848901` | TEXT | FHOD3 SNP genotype |
| `rs151313792` | TEXT | FHOD3 SNP genotype |
| `vep_symbol` | TEXT | VEP gene symbol |
| `vep_protein_position` | REAL | |
| `vep_amino_acids` | TEXT | |
| `sarcomere_hcm` | INTEGER | 1 = sarcomere-positive HCM |
| `path_gene` | TEXT | Pathogenic gene (e.g. MYH7, MYBPC3) |
| `age_at_diagnosis` | REAL | Age at HCM diagnosis (years) |
| `age_at_first_visit` | REAL | |
| `youngest_event_age` | REAL | Age at earliest clinical event |
| `death_ooca_composite` | REAL | |
| `hf_composite` | REAL | |
| `septal_reduction_age` | REAL | Age at septal reduction procedure |
| `oht_or_list_age` | REAL | Age at transplant listing |
| `oohca_age` | REAL | Age at out-of-hospital cardiac arrest |
| `afib_age` | REAL | Age at first atrial fibrillation |
| `death_age` | REAL | Age at death |
| `afib_ablation_age` | REAL | Age at AFib ablation |
| `stroke_age` | REAL | Age at stroke |
| `icd_age` | REAL | Age at ICD implant |
| `age_progress_nyha3_4` | REAL | Age at NYHA class III/IV progression |

---

### `tissue_bank`

One row per patient. Tracks biospecimen collection.

| Column | Type | Notes |
|---|---|---|
| `genetic_id` | INTEGER | PK + FK → id_bridge |
| `tissue_collection` | INTEGER | 1 = collected |
| `blood_collection` | INTEGER | |
| `tissue_powder` | INTEGER | |
| `reconsent` | INTEGER | |
| `gender` | INTEGER | |
| `cardiomyopathy` | INTEGER | Diagnosis code (0–6) |
| `arrhythmia` | INTEGER | |
| `valvular_disease` | INTEGER | |
| `blood_pressure` | INTEGER | |
| `blood_vessel` | INTEGER | |
| `cardio_onc` | INTEGER | |
| `cardiac_cath` | INTEGER | |
| `cardiac_cath_at_blood_collect` | INTEGER | |
| `pathology_sample_number` | TEXT | |
| `paraffin_block` | INTEGER | |
| `tissue_sample` | INTEGER | 1 = tissue sample collected |
| `blood_sample` | INTEGER | 1 = blood sample collected |
| `dna_from_blood` | INTEGER | 1 = DNA extracted from blood |
| `preop_blood` | INTEGER | |
| `postop_blood` | INTEGER | |
| `patient_copy_received` | INTEGER | |

---

### `tissue_bank_echo`

Echocardiogram measurements. Multiple echo records may exist per patient.

| Column | Type | Notes |
|---|---|---|
| `echo_id` | INTEGER | Auto-increment primary key |
| `genetic_id` | INTEGER | FK → id_bridge |
| `ivsd` | REAL | Interventricular septum diastolic (cm) |
| `lvidd` | REAL | LV internal diameter diastolic (cm) |
| `lvids` | REAL | LV internal diameter systolic (cm) |
| `lvpw` | REAL | LV posterior wall (cm) |
| `la_dimension` | REAL | Left atrial dimension (mm) |
| `lv_ef` | REAL | LV ejection fraction (%) |
| `max_wall_thickness` | REAL | Maximum wall thickness (mm) |
| `rest_gradient_mmhg` | REAL | Resting LVOT gradient (mmHg) |
| `resting_pressure_gradient` | INTEGER | |
| `valsalva_gradient_mmhg` | REAL | |
| `valsalva_pressure_gradient` | INTEGER | |
| `exercise_gradient_mmhg` | REAL | |
| `exercise_pressure_gradient` | INTEGER | |
| `preop_myectomy` | INTEGER | |
| `postop_myectomy` | INTEGER | |
| `sam` | INTEGER | Systolic anterior motion |
| `sam_with_contact` | INTEGER | |
| `lvot_diam` | REAL | LVOT diameter (cm) |
| `ao_root_diameter` | REAL | Aortic root diameter (cm) |
| `edv_mod_sp4` | REAL | End-diastolic volume (mL) |
| `esv_mod_sp4` | REAL | End-systolic volume (mL) |
| `sv_mod_sp4` | REAL | Stroke volume (mL) |
| `aortic_hr` | REAL | |
| `ascending_aorta_diam` | REAL | |
| `rvsp` | REAL | RV systolic pressure (mmHg) |
| `tr_velocity` | REAL | Tricuspid regurgitation velocity (m/s) |
| `discussion` | TEXT | |
| `coarctation_of_aorta` | INTEGER | |
| `other_congenital_defect` | INTEGER | |

---

### `cmr_tte`

Cardiac MRI and TTE measurements from clinical records. Joins to id_bridge via `clin_id`.

| Column | Type | Notes |
|---|---|---|
| `record_id` | INTEGER | Auto-increment primary key |
| `clin_id` | INTEGER | FK → id_bridge.clin_id |
| `tte_location_max_thickness` | TEXT | Location of maximum wall thickness on TTE |
| `tte_max_wall_thickness_mm` | REAL | Max wall thickness on TTE (mm) |
| `tte_lvot_gradient_mmhg` | REAL | LVOT gradient on TTE (mmHg) |
| `tte_sam` | TEXT | Systolic anterior motion (Yes/No) |
| `tte_lvot_gradient_valsalva` | REAL | LVOT gradient with Valsalva |
| `tte_mid_cav_obstruction_gradient` | REAL | |
| `tte_la_size_mm` | REAL | Left atrial size on TTE (mm) |
| `tte_mitral_regurgitation` | REAL | |
| `tte_lvedd_mm` | REAL | LV end-diastolic diameter (mm) |
| `tte_lvesd_mm` | REAL | LV end-systolic diameter (mm) |
| `tte_rvsp` | TEXT | RV systolic pressure |
| `apical_hcm` | INTEGER | 1 = apical HCM |
| `severe_aortic_stenosis` | TEXT | |
| `tte_post_ex_lvot_obstruction` | REAL | Post-exercise LVOT gradient |
| `tte_post_ex_mitral_regurg` | REAL | |
| `tte_post_ex_mid_cav_obstruction` | REAL | |
| `cmr_location_max_wall_thickness` | TEXT | Location of max wall thickness on CMR |
| `cmr_lv_mass_index` | REAL | LV mass index (g/m²) |
| `cmr_lv_max` | REAL | Maximum LV wall thickness on CMR (mm) |
| `cmr_ls_size` | REAL | |
| `cmr_lved_volume` | REAL | LV end-diastolic volume (mL) |
| `cmr_lv_stroke_volume` | REAL | |
| `cmr_lves_volume` | REAL | LV end-systolic volume (mL) |
| `cmr_rved_volume` | REAL | RV end-diastolic volume (mL) |
| `cmr_lge_present` | TEXT | Late gadolinium enhancement: "Yes" or "No" |
| `cmr_rves_volume` | REAL | RV end-systolic volume (mL) |

---

## CSV format for data loading

Each CSV file must have a header row matching the column names above. Empty cells are loaded as NULL.
The `scripts/seed_db.py` script handles type coercion automatically.

Example for `id_bridge.csv`:
```
genetic_id,clin_id
1001,9000001
1002,9000002
1003,
```
