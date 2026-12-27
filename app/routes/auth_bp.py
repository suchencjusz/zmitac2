import re
import time

from crud.player import get_player_by_nick
from extensions import db
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

auth_bp = Blueprint("auth", __name__)

MAX_FAILED_LOGINS = 5
MAX_FAILED_LOGINS_IP = 20
FAILED_LOGINS_WINDOW = 300  # sekundy
failed_logins = {}  # nick albo ("ip", adres) -> czasy nieudanych prob


def _too_many_failed_logins(key, limit):
    now = time.time()
    attempts = [t for t in failed_logins.pop(key, []) if now - t < FAILED_LOGINS_WINDOW]
    if attempts:
        failed_logins[key] = attempts
    return len(attempts) >= limit


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        nick = request.form.get("nick")
        password = request.form.get("password")

        if not nick or not password:
            flash("Proszę wypełnić wszystkie pola!", "error")
            
            return render_template("auth/login.html")

        ip_key = ("ip", request.remote_addr)

        if _too_many_failed_logins(nick, MAX_FAILED_LOGINS) or _too_many_failed_logins(ip_key, MAX_FAILED_LOGINS_IP):
            flash("Za dużo nieudanych prób logowania, spróbuj za kilka minut.", "error")
            
            return render_template("auth/login.html"), 429

        player = get_player_by_nick(db.session, nick)
        if player and check_password_hash(player.password, password):
            failed_logins.pop(nick, None)
            
            login_user(player)
            
            flash("Zalogowano pomyślnie!", "success")
            next_page = request.args.get("next", "")
            
            # tylko sciezki na naszej stronie: jeden / na poczatku, bez \ i bialych znakow
            if re.fullmatch(r"/(?!/)[^\\\s]*", next_page):
                return redirect(next_page)
            return redirect(url_for("index.index"))

        for key in (nick, ip_key):
            failed_logins.setdefault(key, []).append(time.time())
        flash("Nieprawidłowy nick lub hasło!", "error")

    return render_template("auth/login.html")


@auth_bp.route("/change_password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        old_password = request.form.get("old_password")
        new_password = request.form.get("new_password")
        new_password2 = request.form.get("new_password2")

        if not old_password or not new_password or not new_password2:
            flash("Proszę wypełnić wszystkie pola!", "error")
            return render_template("auth/change_password.html")

        if not check_password_hash(current_user.password, old_password):
            flash("Nieprawidłowe stare hasło!", "error")
            return render_template("auth/change_password.html")

        if new_password != new_password2:
            flash("Nowe hasła nie są takie same!", "error")
            return render_template("auth/change_password.html")

        if len(new_password) < 10:
            flash("Nowe hasło musi mieć co najmniej 10 znaków!", "error")
            return render_template("auth/change_password.html")

        current_user.password = generate_password_hash(new_password)

        db.session.commit()
        flash("Hasło zostało zmienione!", "success")
        return redirect(url_for("index.index"))

    return render_template("auth/change_password.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Zostałeś wylogowany.", "info")
    return redirect(url_for("index.index"))
