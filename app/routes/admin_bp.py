import ast
import csv
import datetime
import io
import json
import os
import secrets

from crud.game_mode import create_game_mode, get_game_mode_by_name, get_game_modes, update_game_mode
from crud.player import create_player, delete_player, get_all_players, get_deletable_players, get_player_by_nick
from decorators import admin_required
from extensions import db, init_db
from flask import Blueprint, Response, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from flask_wtf.csrf import CSRFProtect
from models.models import GameMode, Match, Player
from schemas.schemas import MatchCreateWithPlayersID, PlayerCreate
from services import transfer_service
from services.match_service import MatchService
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

csrf = CSRFProtect()

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/change_someone_password", methods=["GET", "POST"])
@login_required
@admin_required
def change_someone_password():
    if request.method == "POST":
        player_id = request.form.get("player_id")
        new_password = request.form.get("new_password")

        if not player_id or not new_password:
            flash("Proszę wypełnić wszystkie pola!", "error")
            return render_template("admin/change_someone_password.html")

        player = Player.query.get(player_id)

        if not player:
            flash("Gracz nie istnieje!", "error")
            return render_template("admin/change_someone_password.html")

        if player.admin:
            flash("Nie możesz zmienić hasła administratora!", "error")
            return render_template("admin/change_someone_password.html")

        player.password = generate_password_hash(new_password)
        db.session.commit()
        flash("Hasło zmienione pomyślnie!", "success")
        return redirect(url_for("admin.change_someone_password"))

    players = get_all_players(db.session)
    return render_template("admin/change_someone_password.html", players=players)


@admin_bp.route("/change_someone_nick", methods=["GET", "POST"])
@login_required
@admin_required
def change_someone_nick():
    if request.method == "POST":
        player = db.session.get(Player, request.form.get("player_id", type=int) or 0)
        new_nick = request.form.get("new_nick", "").strip()

        if not player or not new_nick:
            flash("Proszę wypełnić wszystkie pola!", "error")
        elif player.nick == os.environ.get("ADMIN_NICK", "admin"):
            # przy starcie aplikacja szuka admina po tym nicku i utworzylaby drugiego
            flash("Nicku głównego admina nie można zmienić.", "error")
        elif get_player_by_nick(db.session, new_nick):
            flash("Gracz o takim nicku już istnieje!", "error")
        else:
            player.nick = new_nick
            db.session.commit()
            flash("Nick zmieniony pomyślnie!", "success")
        return redirect(url_for("admin.change_someone_nick"))

    players = get_all_players(db.session)
    return render_template("admin/change_someone_nick.html", players=players)


@admin_bp.route("/change_someone_permissions", methods=["GET", "POST"])
@login_required
@admin_required
def change_someone_permissions():
    if request.method == "POST":
        player_id = request.form.get("player_id")
        admin_perm = request.form.get("admin") == "true"
        judge_perm = request.form.get("judge") == "true"

        if not player_id:
            flash("Proszę wybrać gracza!", "error")
            return redirect(url_for("admin.change_someone_permissions"))

        player = Player.query.get(player_id)
        if not player:
            flash("Gracz nie istnieje!", "error")
            return redirect(url_for("admin.change_someone_permissions"))

        player.admin = admin_perm
        player.judge = judge_perm
        db.session.commit()
        flash("Uprawnienia zaktualizowane pomyślnie!", "success")
        return redirect(url_for("admin.change_someone_permissions"))

    players = get_all_players(db.session)
    return render_template("admin/change_someone_permissions.html", players=players)


@admin_bp.route("/update_player_permissions", methods=["GET", "POST"])
@login_required
@admin_required
def update_player_permissions():
    if request.method == "GET":
        player_id = request.args.get("player_id")
        if not player_id:
            return "Wybierz gracza", 400
        player = Player.query.get_or_404(player_id)
        return render_template("admin/_permissions_fragment.html", player=player)

    player_id = request.form.get("player_id")
    player = Player.query.get_or_404(player_id)

    player.admin = request.form.get("admin") == "on"
    player.judge = request.form.get("judge") == "on"
    db.session.commit()

    flash("Uprawnienia zostały zaktualizowane", "success")
    return redirect(url_for("admin.change_someone_permissions"))


@admin_bp.route("/add_gamemode", methods=["GET", "POST"])
@login_required
@admin_required
def add_gamemode():
    if request.method == "POST":
        name = request.form.get("name")
        description = request.form.get("description")

        if not name or not description:
            flash("Proszę wypełnić wszystkie pola!", "error")
            return render_template("admin/add_gamemode.html")

        gamemode_in_db = get_game_mode_by_name(db.session, name)

        if gamemode_in_db:
            update_game_mode(db.session, gamemode_in_db.id, GameMode(name=name, description=description))
        else:
            create_game_mode(db.session, GameMode(name=name, description=description))

        flash("Pomyślnie dodano nowy tryb gry!", "success")

        return redirect(url_for("admin.add_gamemode"))

    gamemodes = get_game_modes(db.session)

    return render_template("admin/add_gamemode.html", gamemodes=gamemodes)


@admin_bp.route("/import_matches", methods=["GET", "POST"])
@login_required
@admin_required
def import_matches():
    if request.method == "POST":
        if Match.query.first():
            flash("Mecze można importować tylko do pustej bazy.", "error")
            return redirect(url_for("admin.import_matches"))

        file = request.files.get("file")
        if not file:
            flash("Proszę wybrać plik!", "error")
            return redirect(url_for("admin.import_matches"))

        if file.filename.lower().endswith(".json"):
            try:
                count = transfer_service.import_matches(db.session, file.read())
                flash(f"Zaimportowano {count} meczy.", "success")
            except ValueError as e:
                db.session.rollback()
                flash(f"Nic nie zaimportowano. {e}", "error")
            except SQLAlchemyError:
                db.session.rollback()
                flash("Nic nie zaimportowano. Baza odrzuciła dane z pliku.", "error")
            return redirect(url_for("admin.import_matches"))

        try:
            csv_content = file.stream.read().decode("utf-8").splitlines()
            csv_reader = csv.reader(csv_content)
            next(csv_reader)  # skip header

            rows = list(csv_reader)
            rows.reverse()

            game_mode = get_game_mode_by_name(db.session, "8-ball")
            if not game_mode:
                flash("Brak domyślnego trybu gry '8-ball'!", "error")
                return redirect(url_for("admin.import_matches"))

            imported_count = 0
            skipped_count = 0

            for row in rows:
                if len(row) != 6:
                    skipped_count += 1
                    continue

                _, a_str, b_str, winner, date_str, multi_game_str = row

                try:
                    team_a = ast.literal_eval(a_str)
                    team_b = ast.literal_eval(b_str)
                except Exception:
                    skipped_count += 1
                    continue

                try:
                    match_date = datetime.datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    match_date = datetime.datetime.now()

                team_a_ids = []
                team_b_ids = []

                for nick in team_a:
                    player = get_player_by_nick(db.session, nick)
                    if not player:
                        player_data = PlayerCreate(
                            nick=nick,
                            password=generate_password_hash(secrets.token_urlsafe(16)),
                            admin=False,
                            judge=False,
                            elo=1000.0,
                        )
                        player = create_player(db.session, player_data)
                    team_a_ids.append(player.id)

                for nick in team_b:
                    player = get_player_by_nick(db.session, nick)
                    if not player:
                        player_data = PlayerCreate(
                            nick=nick,
                            password=generate_password_hash(secrets.token_urlsafe(16)),
                            admin=False,
                            judge=False,
                            elo=1000.0,
                        )
                        player = create_player(db.session, player_data)
                    team_b_ids.append(player.id)

                winner = winner.lower().strip()
                if winner == "a":
                    winners_ids = team_a_ids
                    losers_ids = team_b_ids
                elif winner == "b":
                    winners_ids = team_b_ids
                    losers_ids = team_a_ids
                else:
                    skipped_count += 1
                    continue

                match_data = MatchCreateWithPlayersID(
                    date=match_date,
                    is_ranked=True,
                    additional_info="Import z CSV",
                    game_mode_id=game_mode.id,
                    creator_id=current_user.id,
                    players_ids_winners=winners_ids,
                    players_ids_losers=losers_ids,
                )

                try:
                    MatchService.process_match(db.session, match_data, recalculate=False)
                    imported_count += 1
                except Exception as e:
                    print(f"Error importing match: {e}")
                    skipped_count += 1
                    continue

            # raz na koncu, przeliczanie po kazdym meczu trwaloby za dlugo
            MatchService.recalculate_elo(db.session)
            db.session.commit()

            flash(f"Zaimportowano {imported_count} meczy. Pominięto {skipped_count}.", "success")

        except Exception as e:
            flash(f"Błąd podczas importu: {str(e)}", "error")
            return redirect(url_for("admin.import_matches"))

        return redirect(url_for("admin.import_matches"))

    return render_template("admin/import_matches.html")


@admin_bp.route("/export_zmitac2")
@login_required
@admin_required
def export_zmitac2():
    data = json.dumps(transfer_service.export_matches(db.session), ensure_ascii=False, indent=2)
    filename = f"zmitac2-{datetime.date.today()}.json"
    return Response(
        data,
        mimetype="application/json",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@admin_bp.route("/export_matches")
@login_required
@admin_required
def export_matches():
    # ten sam format co import: id,a,b,winner,date,multi_game (od najnowszego), a = zwyciezcy
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "a", "b", "winner", "date", "multi_game"])

    matches = Match.query.order_by(Match.date.desc(), Match.id.desc()).all()
    for match in matches:
        winners = [mp.player.nick for mp in match.players if mp.is_winner]
        losers = [mp.player.nick for mp in match.players if not mp.is_winner]
        writer.writerow([match.id, winners, losers, "a", match.date.strftime("%Y-%m-%d %H:%M:%S"), len(winners) > 1])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=matches.csv"},
    )


@admin_bp.route("/delete_last_match", methods=["GET", "POST"])
@login_required
@admin_required
def delete_last_match():
    if request.method == "POST":
        # id z formularza, zeby nie usunac innego meczu, jesli ktos w miedzyczasie dodal nowy
        if MatchService.delete_last_match(db.session, request.form.get("match_id", type=int)):
            flash("Mecz usunięty, ELO cofnięte.", "success")
        else:
            flash("To już nie jest ostatni mecz, sprawdź jeszcze raz.", "error")
        return redirect(url_for("admin.delete_last_match"))

    match = Match.query.order_by(Match.id.desc()).first()
    return render_template("admin/delete_last_match.html", match=match)


@admin_bp.route("/delete_player", methods=["GET", "POST"])
@login_required
@admin_required
def remove_player():
    players = get_deletable_players(db.session)

    if request.method == "POST":
        player_id = request.form.get("player_id", type=int)

        if player_id in [p.id for p in players]:
            delete_player(db.session, player_id)
            flash("Gracz usunięty.", "success")
        else:
            flash("Tego gracza nie można usunąć.", "error")
        return redirect(url_for("admin.remove_player"))

    return render_template("admin/delete_player.html", players=players)


@admin_bp.route("/clear_db", methods=["GET", "POST"])
@login_required
@admin_required
def clear_db():
    if request.method == "POST":
        if not check_password_hash(current_user.password, request.form.get("password", "")):
            flash("Nieprawidłowe hasło!", "error")
            return redirect(url_for("admin.clear_db"))

        try:
            meta = db.metadata
            for table in reversed(meta.sorted_tables):
                db.session.execute(table.delete())
            db.session.commit()
            init_db(current_app)  # z powrotem admin z env i domyslny tryb gry, inaczej nikt sie nie zaloguje
            flash("Baza danych została wyczyszczona pomyślnie.", "success")
        except Exception as e:
            db.session.rollback()
            flash(f"Wystąpił błąd podczas czyszczenia bazy danych: {str(e)}", "error")
        return redirect(url_for("admin.clear_db"))

    return render_template("admin/clear_db.html")
