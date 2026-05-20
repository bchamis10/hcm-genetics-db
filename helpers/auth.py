"""
helpers/auth.py
Password protection for the HCM Genetics Database Flask app.

How it works:
  - A single shared password (read from APP_PASSWORD in .env) gates the whole site.
  - When a user hits ANY page without being logged in, the require_login() function
    (registered as a before_request hook in app.py) redirects them to /login.
  - /login shows a form. If the submitted password matches, session['logged_in'] = True.
  - /logout clears the session.

To change the password: update APP_PASSWORD in your .env file.
"""
import os
from flask import request, session, redirect, url_for, render_template

PASSWORD = os.environ.get("APP_PASSWORD", "")

PUBLIC_ENDPOINTS = {"login", "static"}


def login():
    error = None
    if request.method == "POST":
        if not PASSWORD:
            error = "Server misconfiguration: APP_PASSWORD is not set. Contact the administrator."
        elif request.form.get("password", "") == PASSWORD:
            session["logged_in"] = True
            return redirect(url_for("home"))
        else:
            error = "Incorrect password. Try again."
    return render_template("login.html", error=error)


def logout():
    session.clear()
    return redirect(url_for("login"))


def require_login():
    if request.endpoint in PUBLIC_ENDPOINTS:
        return None
    if session.get("logged_in"):
        return None
    return redirect(url_for("login"))
