def test_home_and_matches_pages_render_with_empty_db(test_client):
    assert test_client.get("/").status_code == 200
    assert test_client.get("/match/all").status_code == 200


def test_exported_matches_can_be_imported_back(app, test_client):
    import io

    from models.models import Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    csv_data = (
        "id,a,b,winner,date,multi_game\n"
        "2,\"['b', 'c']\",\"['d', 'e']\",b,2025-07-02 13:07:00,True\n"
        "1,['a'],['b'],a,2025-07-02 13:00:00,False\n"
    )
    test_client.post("/admin/import_matches", data={"file": (io.BytesIO(csv_data.encode()), "m.csv")})

    exported = test_client.get("/admin/export_matches")
    assert exported.status_code == 200

    lines = exported.get_data(as_text=True).splitlines()
    assert lines[0] == "id,a,b,winner,date,multi_game"
    assert len(lines) == 3
    assert "2025-07-02 13:07:00" in lines[1]  # najnowszy pierwszy

    with app.app_context():
        from extensions import db

        db.session.query(Match).delete()
        db.session.commit()



def test_clear_db_keeps_admin_and_default_game_mode(app, test_client):
    from models.models import GameMode, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    test_client.post("/admin/clear_db", data={"password": "admin123"})

    with app.app_context():
        assert Player.query.filter_by(nick="admin").first() is not None
        assert GameMode.query.filter_by(name="8-ball").first() is not None


def test_snow_season_dates():
    from datetime import datetime

    from main import is_snow_season

    assert not is_snow_season(datetime(2026, 12, 5, 23, 59))
    assert is_snow_season(datetime(2026, 12, 6))
    assert is_snow_season(datetime(2026, 12, 31, 23, 59))
    assert not is_snow_season(datetime(2027, 1, 1))
    assert not is_snow_season(datetime(2026, 6, 6))


def test_clear_db_needs_password(app, test_client):
    from extensions import db
    from models.models import Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    db.session.add(Player(nick="zostaje", password="x"))
    db.session.commit()

    test_client.post("/admin/clear_db", data={"password": "zle"})

    assert Player.query.filter_by(nick="zostaje").first() is not None


def test_admin_deletes_last_match_and_only_players_without_matches(app, test_client):
    from extensions import db
    from models.models import Match, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    db.session.add_all([Player(nick="x1", password="x"), Player(nick="x2", password="x")])
    db.session.commit()
    x1, x2 = (Player.query.filter_by(nick=n).first().id for n in ("x1", "x2"))

    form = {"players1": x1, "players2": x2, "winner": x1, "ranked": "1", "date": "2026-01-01", "time": "12:00"}
    test_client.post("/match/add", data=form)
    test_client.post("/match/add", data=form)
    first, last = (m.id for m in Match.query.order_by(Match.id).all()[-2:])
    elo_after_two = db.session.get(Player, x1).elo

    test_client.post("/admin/delete_last_match", data={"match_id": first})
    assert db.session.get(Match, first) is not None

    assert test_client.get("/admin/delete_last_match").status_code == 200
    test_client.post("/admin/delete_last_match", data={"match_id": last})
    db.session.expire_all()
    assert db.session.get(Match, last) is None
    assert 1000 < db.session.get(Player, x1).elo < elo_after_two

    test_client.post("/admin/delete_player", data={"player_id": x1})
    assert db.session.get(Player, x1) is not None

    test_client.post("/admin/delete_last_match", data={"match_id": first})
    db.session.expire_all()
    assert round(db.session.get(Player, x1).elo, 6) == round(db.session.get(Player, x2).elo, 6) == 1000

    test_client.post("/admin/delete_player", data={"player_id": x1})
    db.session.expire_all()
    assert db.session.get(Player, x1) is None


def test_admin_changes_nick(app, test_client):
    from extensions import db
    from models.models import Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    db.session.add_all([Player(nick="stary", password="x"), Player(nick="zajety", password="x")])
    db.session.commit()
    player_id = Player.query.filter_by(nick="stary").first().id
    admin_id = Player.query.filter_by(nick="admin").first().id

    assert test_client.get("/admin/change_someone_nick").status_code == 200
    test_client.post("/admin/change_someone_nick", data={"player_id": player_id, "new_nick": "zajety"})
    test_client.post("/admin/change_someone_nick", data={"player_id": admin_id, "new_nick": "szef"})
    db.session.expire_all()
    assert db.session.get(Player, player_id).nick == "stary"
    assert db.session.get(Player, admin_id).nick == "admin"

    test_client.post("/admin/change_someone_nick", data={"player_id": player_id, "new_nick": " nowy "})
    db.session.expire_all()
    assert db.session.get(Player, player_id).nick == "nowy"


def test_team_match_page_shows_all_players_and_no_passwords(app, test_client):
    from extensions import db
    from models.models import Match, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    players = [Player(nick=f"druzyna{i}", password="tajny-hash") for i in range(4)]
    db.session.add_all(players)
    db.session.commit()
    ids = [p.id for p in players]

    form = {"teams": "1", "players1": ids[:2], "players2": ids[2:], "winner": "A", "date": "2026-01-01", "time": "12:00"}
    test_client.post("/match/add", data=form)
    match_id = Match.query.order_by(Match.id.desc()).first().id

    page = test_client.get(f"/match/{match_id}").get_data(as_text=True)
    assert "tajny-hash" not in page
    assert all(f"druzyna{i}" in page for i in range(4))


def test_only_admin_can_set_match_date(app, test_client):
    import datetime

    from extensions import db
    from models.models import Match, Player
    from werkzeug.security import generate_password_hash

    judge = Player(nick="sedzia", password=generate_password_hash("Haslo123!"), judge=True)
    players = [Player(nick=f"gracz{i}", password="x") for i in range(2)]
    db.session.add_all([judge, *players])
    db.session.commit()
    a, b = [p.id for p in players]
    form = {"players1": a, "players2": b, "winner": a, "date": "2020-01-01", "time": "12:00"}

    def add_match_as(nick, password):
        test_client.post("/auth/login", data={"nick": nick, "password": password})
        test_client.post("/match/add", data=form)
        test_client.get("/auth/logout")
        return Match.query.order_by(Match.id.desc()).first().date

    judge_date = add_match_as("sedzia", "Haslo123!")
    assert abs(datetime.datetime.now() - judge_date) < datetime.timedelta(minutes=1)
    assert add_match_as("admin", "admin123") == datetime.datetime(2020, 1, 1, 12, 0)


def import_csv(test_client, *rows):
    import io

    content = "\n".join(["id,a,b,winner,date,multi_game", *rows])
    data = {"file": (io.BytesIO(content.encode()), "m.csv")}
    return test_client.post("/admin/import_matches", data=data, follow_redirects=True).get_data(as_text=True)


def test_import_of_unsorted_matches_counts_elo_by_date(app, test_client):
    from models.models import Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    import_csv(
        test_client,
        "1,['i1'],['i2'],a,2025-07-02 12:00:00,False",
        "2,['i1'],['i2'],a,2025-07-03 12:00:00,False",
    )

    older, newer = Match.query.order_by(Match.date).all()
    changes = [next(mp.elo_change for mp in m.players if mp.is_winner) for m in (older, newer)]
    assert changes[0] == 19
    assert changes[1] < 19


def test_import_only_without_existing_matches(app, test_client):
    from models.models import Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    row = "1,['i1'],['i2'],a,2025-07-02 12:00:00,False"
    import_csv(test_client, row)
    page = import_csv(test_client, row)

    assert "tylko do pustej bazy" in page
    assert Match.query.count() == 1


def test_match_from_the_future_is_rejected(app, test_client):
    import datetime

    from extensions import db
    from models.models import Match, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    players = [Player(nick=f"gracz{i}", password="x") for i in range(2)]
    db.session.add_all(players)
    db.session.commit()
    a, b = [p.id for p in players]

    def add(date):
        form = {"players1": a, "players2": b, "winner": a, "date": f"{date:%Y-%m-%d}", "time": f"{date:%H:%M}"}
        return test_client.post("/match/add", data=form, follow_redirects=True).get_data(as_text=True)

    now = datetime.datetime.now()
    assert "z przyszłości" in add(now + datetime.timedelta(minutes=5))
    assert Match.query.count() == 0
    add(now)
    assert Match.query.count() == 1


def test_player_page_works_with_slash_in_nick(app, test_client):
    from extensions import db
    from flask import url_for
    from models.models import Player

    db.session.add(Player(nick="ac/dc", password="x"))
    db.session.commit()
    with app.test_request_context():
        url = url_for("player.info", player_nick="ac/dc")

    page = test_client.get(url)
    assert page.status_code == 200
    assert "<h2>ac/dc</h2>" in page.get_data(as_text=True)


def test_winner_must_play_in_the_match(app, test_client):
    from extensions import db
    from models.models import Match, Player

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    players = [Player(nick=f"gracz{i}", password="x") for i in range(3)]
    db.session.add_all(players)
    db.session.commit()
    a, b, spectator = [p.id for p in players]

    form = {"players1": a, "players2": b, "date": "2026-01-01", "time": "12:00"}
    for forged in ({"winner": spectator}, {"winner": "glupoty"}, {"winner": "C", "teams": "1"}):
        page = test_client.post("/match/add", data=form | forged, follow_redirects=True).get_data(as_text=True)
        assert "Zwycięzca musi grać w tym meczu" in page
    assert Match.query.count() == 0

    test_client.post("/match/add", data=form | {"winner": b})
    assert Match.query.count() == 1


def add_two_players():
    from extensions import db
    from models.models import Player

    players = [Player(nick=f"gracz{i}", password="x") for i in range(2)]
    db.session.add_all(players)
    db.session.commit()
    return [p.id for p in players]


def test_match_can_be_added_when_default_game_mode_has_other_id(app, test_client):
    # tak jest na postgresie po wyczyszczeniu bazy
    from extensions import db
    from models.models import GameMode, Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    a, b = add_two_players()
    db.session.delete(db.session.get(GameMode, 1))
    db.session.commit()
    db.session.add(GameMode(id=7, name="8-ball"))
    db.session.commit()

    form = {"players1": a, "players2": b, "winner": a, "date": "2026-01-01", "time": "12:00"}
    test_client.post("/match/add", data=form)
    assert Match.query.one().game_mode_id == 7


def test_warning_when_same_players_have_a_match_within_five_minutes(app, test_client):
    from models.models import Match

    test_client.post("/auth/login", data={"nick": "admin", "password": "admin123"})
    a, b = add_two_players()

    def add(time, winner):
        form = {"players1": a, "players2": b, "winner": winner, "date": "2026-01-01", "time": time}
        return test_client.post("/match/add", data=form, follow_redirects=True).get_data(as_text=True)

    warning = "Ci sami gracze mają już mecz"
    assert warning not in add("12:00", a)
    assert warning in add("12:05", b)
    assert warning not in add("12:11", a)
    assert Match.query.count() == 3  # samo ostrzezenie, bez blokady


def test_judge_cannot_open_any_admin_page(app, test_client):
    from extensions import db
    from models.models import Player
    from werkzeug.security import generate_password_hash

    db.session.add(Player(nick="sedzia", password=generate_password_hash("Haslo123!"), judge=True))
    db.session.commit()
    test_client.post("/auth/login", data={"nick": "sedzia", "password": "Haslo123!"})
    assert test_client.get("/match/add").status_code == 200

    rules = [rule for rule in app.url_map.iter_rules() if rule.endpoint.startswith("admin.")]
    assert len(rules) > 5
    for rule in rules:
        response = test_client.open(rule.rule, method="GET" if "GET" in rule.methods else "POST")
        assert response.status_code == 302 and response.location == "/", rule.rule
