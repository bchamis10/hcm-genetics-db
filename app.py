#!/usr/bin/env python3
import os
import json
from dotenv import load_dotenv

load_dotenv()

from flask import Flask, Response, request, render_template

from helpers.auth import login as _login, logout as _logout, require_login
from helpers.queries import (
    echo_page  as _echo_page,
    echo_data  as _echo_data,
    events_page as _events_page,
    events_data as _events_data,
    tissue_page as _tissue_page,
    tissue_data as _tissue_data,
    fhod3_query as _fhod3_query,
)
from helpers.utils import download_data

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-in-production")

app.before_request(require_login)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/query/echo", methods=["GET"])
def echo_page():
    return _echo_page()


@app.route("/query/echo/data", methods=["POST"])
def echo_data():
    return _echo_data()


@app.route("/query/events", methods=["GET"])
def events_page():
    return _events_page()


@app.route("/query/events/data", methods=["POST"])
def events_data():
    return _events_data()


@app.route("/query/tissue", methods=["GET"])
def tissue_page():
    return _tissue_page()


@app.route("/query/tissue/data", methods=["POST"])
def tissue_data():
    return _tissue_data()


@app.route("/query/fhod3", methods=["GET", "POST"])
def fhod3_page():
    return _fhod3_query()


@app.route("/help")
def help_page():
    return render_template("help.html")


@app.route("/download", methods=["POST"])
def download():
    name = request.form.get("filename", "export.csv")
    data = request.form.get("data", "")
    return Response(
        data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={name}"},
    )


@app.route("/dl", methods=["POST"])
def dl():
    rows = json.loads(request.form.get("json", "[]"))
    name = request.form.get("name", "export.csv")
    typ  = request.form.get("type", "csv")
    return download_data(rows, name, typ)


@app.route("/login", methods=["GET", "POST"])
def login():
    return _login()


@app.route("/logout")
def logout():
    return _logout()


@app.errorhandler(500)
def internal_error(e):
    import traceback
    return f"<pre>{traceback.format_exc()}</pre>", 500


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0")
