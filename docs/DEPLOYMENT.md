# Deployment Guide

This guide walks a PI through hosting the HCM Genetics Database on their own Linux server (Ubuntu/Debian or RHEL/CentOS). No prior Flask or server administration experience is assumed.

---

## Overview

The application is a **Python/Flask** web app backed by a **SQLite** database. You need:

- A Linux server (physical, VM, or cloud instance) with a public IP or hostname
- Python 3.10 or newer
- A web server (Apache or Nginx) to forward traffic to Flask
- Your own copy of the database (the `.db` file is not distributed with this repo)

Estimated setup time: **30–60 minutes**.

---

## Step 1 — Install system dependencies

```bash
sudo apt update && sudo apt install -y python3 python3-pip python3-venv git
# For Apache + WSGI (recommended):
sudo apt install -y apache2 libapache2-mod-wsgi-py3
```

> **RHEL/CentOS:** Replace `apt` with `dnf` and `libapache2-mod-wsgi-py3` with `python3-mod_wsgi`.

---

## Step 2 — Clone the repository

```bash
cd /var/www
sudo git clone https://github.com/<your-org>/hcm-genetics-db.git
sudo chown -R $USER:$USER hcm-genetics-db
cd hcm-genetics-db
```

---

## Step 3 — Create a Python virtual environment

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## Step 4 — Configure credentials

```bash
cp .env.example .env
nano .env   # or use any text editor
```

Fill in three values:

| Variable | What to set |
|---|---|
| `DB_PATH` | Absolute path to your `.db` file, e.g. `/var/www/hcm-genetics-db/Team2.db` |
| `APP_PASSWORD` | A strong password (minimum 12 characters). All users share one password. |
| `SECRET_KEY` | A random string for signing cookies. Generate one: `python3 -c "import secrets; print(secrets.token_hex(32))"` |

**Keep `.env` private** — it is excluded from git by `.gitignore`.

---

## Step 5 — Build the database

Place your data CSV files in a `data/` directory (see [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md) for expected column names), then run:

```bash
python3 scripts/seed_db.py
```

This creates `Team2.db` (or whatever `DB_PATH` points to) and loads all tables. Run it again any time you need to reload data.

To verify the database was created correctly:

```bash
sqlite3 Team2.db "SELECT name, COUNT(*) FROM sqlite_master WHERE type='table' GROUP BY name;"
```

---

## Step 6 — Test locally

```bash
python3 app.py
```

Visit `http://localhost:5000`. Log in with your `APP_PASSWORD`. If everything works, proceed to the next step.

Press `Ctrl+C` to stop.

---

## Step 7 — Configure Apache (production)

### 7a — Create the WSGI entry point

Create `/var/www/hcm-genetics-db/wsgi.py`:

```python
import sys
import os
sys.path.insert(0, '/var/www/hcm-genetics-db')

# Load .env before the app imports os.environ values
from dotenv import load_dotenv
load_dotenv('/var/www/hcm-genetics-db/.env')

from app import app as application
```

### 7b — Create the Apache virtual host

Create `/etc/apache2/sites-available/hcm-db.conf`:

```apache
<VirtualHost *:80>
    ServerName your-server-hostname-or-ip

    WSGIDaemonProcess hcmdb python-home=/var/www/hcm-genetics-db/venv \
                             python-path=/var/www/hcm-genetics-db
    WSGIProcessGroup  hcmdb
    WSGIScriptAlias / /var/www/hcm-genetics-db/wsgi.py

    <Directory /var/www/hcm-genetics-db>
        Require all granted
    </Directory>

    Alias /static /var/www/hcm-genetics-db/static
    <Directory /var/www/hcm-genetics-db/static>
        Require all granted
    </Directory>

    ErrorLog  ${APACHE_LOG_DIR}/hcm-db-error.log
    CustomLog ${APACHE_LOG_DIR}/hcm-db-access.log combined
</VirtualHost>
```

### 7c — Enable and restart

```bash
sudo a2enmod wsgi
sudo a2ensite hcm-db
sudo systemctl restart apache2
```

The app is now live at `http://your-server-hostname-or-ip`.

---

## Step 8 — Set file permissions

The app writes plot images to `static/plots/` at runtime. Make sure Apache can write there:

```bash
sudo chown -R www-data:www-data /var/www/hcm-genetics-db/static/plots
sudo chmod 755 /var/www/hcm-genetics-db/static/plots
```

---

## Optional: HTTPS with Let's Encrypt

If your server has a public domain name, add HTTPS (strongly recommended for any server with a login):

```bash
sudo apt install -y certbot python3-certbot-apache
sudo certbot --apache -d your-domain.example.com
```

Certbot will update the Apache config automatically and set up certificate renewal.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Blank page or 500 error | Check `/var/log/apache2/hcm-db-error.log` |
| "APP_PASSWORD is not set" on login page | Confirm `.env` is in the project root and `wsgi.py` calls `load_dotenv()` |
| Charts not showing | Confirm `static/plots/` is writable by the web server user (`www-data`) |
| Database not found | Check `DB_PATH` in `.env`; use an absolute path |
| Can't install packages | Make sure the venv is activated before running `pip install` |

---

## Changing the password

Edit `.env`:

```
APP_PASSWORD=new-strong-password
```

Then restart the web server:

```bash
sudo systemctl restart apache2
```

All existing sessions will remain valid until users log out or the `SECRET_KEY` changes.

---

## Adding a new query

1. Write a new page function and data function in `helpers/queries.py`.
2. Register two routes in `app.py` (GET for the page, POST for the data endpoint).
3. Add a template in `templates/`.
4. Add a nav link in `templates/base.html`.

See the existing echo/events/tissue queries as models.
