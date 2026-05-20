# HCM Genetics Database

A Flask web application for querying a hypertrophic cardiomyopathy (HCM) research database. Built as a final project for BF768 Biological Databases, Spring 2026, Boston University.

The database links genetic, echocardiographic, cardiac MRI, and tissue bank data for a cohort of HCM patients via a central `id_bridge` table.

## Features

- **Echo by genotype** — Search echocardiogram measurements by gene name or ClinVar classification
- **Clinical events by gene** — Mean ages at clinical events (ICD, AFib, death, etc.) per sarcomere gene
- **Tissue bank + CMR** — Cross-reference tissue samples with cardiac MRI findings (LGE status, LV mass index)
- **FHOD3 genotype analysis** — Compare event ages across FHOD3 SNP genotypes (Huggins et al. 2013)
- CSV download for all query results
- Password-protected access

## Quick start

```bash
git clone <repo-url>
cd hcm-genetics-db

python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env: set DB_PATH, APP_PASSWORD, and SECRET_KEY

# Build the database from your data files:
python3 scripts/seed_db.py

python3 app.py
# Open http://localhost:5000
```

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for full server setup instructions.

## Project structure

```
hcm-genetics-db/
├── app.py                  Flask application entry point
├── helpers/
│   ├── auth.py             Password-based session authentication
│   ├── db.py               SQLite connection factory
│   ├── queries.py          All database query functions + chart generation
│   └── utils.py            CSV download and Plotly scatter helper
├── templates/              Jinja2 HTML templates
├── static/                 CSS, JS, images; plots/ written at runtime
├── sql/
│   └── schema.sql          SQLite schema (run once to create the database)
├── scripts/
│   └── seed_db.py          Load CSV data files into the database
├── docs/
│   ├── DEPLOYMENT.md       PI server setup guide
│   └── DATABASE_SCHEMA.md  Table and column reference
├── .env.example            Template for credentials (copy to .env)
├── requirements.txt        Python dependencies
└── .gitignore
```

## Database

The application uses **SQLite** (`Team2.db` by default). The database file is excluded from git — you must supply your own data and run the seed script. See [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md) for the full table reference.

## Authors

George Ghanem · Krishen Patel · Clara Chung · Tsing Escobar · Ben Chamis  
Molecular Cardiology Research Institute, Tufts Medical Center  
BF768 Biological Databases, Spring 2026 — Boston University
