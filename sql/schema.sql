-- HCM Genetics Database — SQLite schema
-- Run this file to create an empty database:
--   sqlite3 Team2.db < sql/schema.sql
-- Then populate it with:
--   python3 scripts/seed_db.py

DROP TABLE IF EXISTS cmr_tte;
DROP TABLE IF EXISTS tissue_bank_echo;
DROP TABLE IF EXISTS tissue_bank;
DROP TABLE IF EXISTS sarcomere_fhod3;
DROP TABLE IF EXISTS genetic_variants;
DROP TABLE IF EXISTS id_bridge;

CREATE TABLE id_bridge (
    genetic_id  INTEGER NOT NULL PRIMARY KEY,
    clin_id     INTEGER
);

CREATE INDEX idx_id_bridge_clin ON id_bridge(clin_id);

CREATE TABLE genetic_variants (
    variant_id            INTEGER PRIMARY KEY AUTOINCREMENT,
    genetic_id            INTEGER NOT NULL,
    variant_number        INTEGER,
    variant_name          TEXT,
    clinvar_adj           TEXT,
    genedx_status         TEXT,
    final_interp          TEXT,
    single_cell_myectomy  TEXT,
    somascan              TEXT,
    wgs                   TEXT,
    comments              TEXT,
    FOREIGN KEY (genetic_id) REFERENCES id_bridge(genetic_id)
);

CREATE INDEX idx_gv_genetic_id ON genetic_variants(genetic_id);
CREATE INDEX idx_variant_name  ON genetic_variants(variant_name);

CREATE TABLE sarcomere_fhod3 (
    genetic_id             INTEGER NOT NULL PRIMARY KEY,
    rs144071785            TEXT,
    rs2303510              TEXT,
    rs2848901              TEXT,
    rs151313792            TEXT,
    vep_symbol             TEXT,
    vep_protein_position   REAL,
    vep_amino_acids        TEXT,
    sarcomere_hcm          INTEGER,
    path_gene              TEXT,
    age_at_diagnosis       REAL,
    age_at_first_visit     REAL,
    youngest_event_age     REAL,
    death_ooca_composite   REAL,
    hf_composite           REAL,
    septal_reduction_age   REAL,
    oht_or_list_age        REAL,
    oohca_age              REAL,
    afib_age               REAL,
    death_age              REAL,
    afib_ablation_age      REAL,
    stroke_age             REAL,
    icd_age                REAL,
    age_progress_nyha3_4   REAL,
    FOREIGN KEY (genetic_id) REFERENCES id_bridge(genetic_id)
);

CREATE TABLE tissue_bank (
    genetic_id                     INTEGER NOT NULL PRIMARY KEY,
    tissue_collection              INTEGER,
    blood_collection               INTEGER,
    tissue_powder                  INTEGER,
    reconsent                      INTEGER,
    gender                         INTEGER,
    cardiomyopathy                 INTEGER,
    arrhythmia                     INTEGER,
    valvular_disease               INTEGER,
    blood_pressure                 INTEGER,
    blood_vessel                   INTEGER,
    cardio_onc                     INTEGER,
    cardiac_cath                   INTEGER,
    cardiac_cath_at_blood_collect  INTEGER,
    pathology_sample_number        TEXT,
    paraffin_block                 INTEGER,
    tissue_sample                  INTEGER,
    blood_sample                   INTEGER,
    dna_from_blood                 INTEGER,
    preop_blood                    INTEGER,
    postop_blood                   INTEGER,
    patient_copy_received          INTEGER,
    FOREIGN KEY (genetic_id) REFERENCES id_bridge(genetic_id)
);

CREATE TABLE tissue_bank_echo (
    echo_id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    genetic_id                  INTEGER,
    ivsd                        REAL,
    lvidd                       REAL,
    lvids                       REAL,
    lvpw                        REAL,
    la_dimension                REAL,
    lv_ef                       REAL,
    max_wall_thickness          REAL,
    rest_gradient_mmhg          REAL,
    resting_pressure_gradient   INTEGER,
    valsalva_gradient_mmhg      REAL,
    valsalva_pressure_gradient  INTEGER,
    exercise_gradient_mmhg      REAL,
    exercise_pressure_gradient  INTEGER,
    preop_myectomy              INTEGER,
    postop_myectomy             INTEGER,
    sam                         INTEGER,
    sam_with_contact            INTEGER,
    lvot_diam                   REAL,
    ao_root_diameter            REAL,
    edv_mod_sp4                 REAL,
    esv_mod_sp4                 REAL,
    sv_mod_sp4                  REAL,
    aortic_hr                   REAL,
    ascending_aorta_diam        REAL,
    rvsp                        REAL,
    tr_velocity                 REAL,
    discussion                  TEXT,
    coarctation_of_aorta        INTEGER,
    other_congenital_defect     INTEGER,
    FOREIGN KEY (genetic_id) REFERENCES id_bridge(genetic_id)
);

CREATE INDEX idx_tbe_genetic_id ON tissue_bank_echo(genetic_id);

CREATE TABLE cmr_tte (
    record_id                           INTEGER PRIMARY KEY AUTOINCREMENT,
    clin_id                             INTEGER,
    tte_location_max_thickness          TEXT,
    tte_max_wall_thickness_mm           REAL,
    tte_lvot_gradient_mmhg              REAL,
    tte_sam                             TEXT,
    tte_lvot_gradient_valsalva          REAL,
    tte_mid_cav_obstruction_gradient    REAL,
    tte_la_size_mm                      REAL,
    tte_mitral_regurgitation            REAL,
    tte_lvedd_mm                        REAL,
    tte_lvesd_mm                        REAL,
    tte_rvsp                            TEXT,
    apical_hcm                          INTEGER,
    severe_aortic_stenosis              TEXT,
    tte_post_ex_lvot_obstruction        REAL,
    tte_post_ex_mitral_regurg           REAL,
    tte_post_ex_mid_cav_obstruction     REAL,
    cmr_location_max_wall_thickness     TEXT,
    cmr_lv_mass_index                   REAL,
    cmr_lv_max                          REAL,
    cmr_ls_size                         REAL,
    cmr_lved_volume                     REAL,
    cmr_lv_stroke_volume                REAL,
    cmr_lves_volume                     REAL,
    cmr_rved_volume                     REAL,
    cmr_lge_present                     TEXT,
    cmr_rves_volume                     REAL,
    FOREIGN KEY (clin_id) REFERENCES id_bridge(clin_id)
);

CREATE INDEX idx_cmr_clin_id ON cmr_tte(clin_id);
