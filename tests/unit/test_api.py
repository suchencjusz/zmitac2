from datetime import datetime

import pytest
from extensions import db
from models.models import Match, MatchPlayer, Player

URLS = ["/api/players", "/api/players/ac/dc", "/api/matches", "/api/matches/1", "/api/stats"]


@pytest.fixture
def api(test_client):
    a = Player(nick="ac/dc", password="tajny-hash", info="tajne-info", elo=1019.04)
    b = Player(nick="bolek", password="tajny-hash", info="tajne-info", elo=981, judge=True)
    db.session.add_all([a, b])
    db.session.commit()

    for i in range(6):
        match = Match(date=datetime(2025, 3, 3 + i, 18, 30), is_ranked=i == 0, creator_id=b.id, game_mode_id=1)
        change = 19.04 if i == 0 else 0
        match.players = [
            MatchPlayer(player_id=a.id, is_winner=True, elo_change=change),
            MatchPlayer(player_id=b.id, is_winner=False, elo_change=-change),
        ]
        db.session.add(match)
        db.session.commit()

    def get(url, status=200):
        response = test_client.get(url)
        assert response.status_code == status, url
        return response.get_json()

    return get


def test_players(api):
    players = api("/api/players")["players"]

    assert [p["nick"] for p in players] == ["ac/dc", "admin", "bolek"]
    first = {key: players[0][key] for key in ("nick", "elo", "matches", "wins", "win_ratio")}
    assert first == {"nick": "ac/dc", "elo": 1019.0, "matches": 6, "wins": 6, "win_ratio": 100.0}
    admin = next(p for p in players if p["nick"] == "admin")
    assert (admin["matches"], admin["wins"], admin["win_ratio"]) == (0, 0, 0)


def test_player_has_elo_history(api):
    history = api("/api/players/ac/dc")["elo_history"]

    assert len(history) == 6
    assert history[0] == {"match_id": 1, "date": "2025-03-03T18:30:00", "elo": 1019.0}


def test_match(api):
    match = api("/api/matches/1")

    assert match["date"] == "2025-03-03T18:30:00"
    assert match["game_mode"] == "8-ball"
    assert match["winners"] == [{"nick": "ac/dc", "elo_change": 19.0}]
    assert match["losers"] == [{"nick": "bolek", "elo_change": -19.0}]


def test_matches_are_paged_from_the_newest(api):
    page = api("/api/matches?limit=2&offset=1")

    assert page["total"] == 6
    assert [m["id"] for m in page["matches"]] == [5, 4]


def test_matches_use_the_same_filters_as_the_page(api):
    assert api("/api/matches?ranked=1")["total"] == 1
    assert api("/api/matches?player=bolek&rival=ac/dc&day=0&hour=18")["total"] == 1


@pytest.mark.parametrize("query", ["month=13", "month=x", "month=", "limit=201", "limit=0", "offset=-1", "mont=3"])
def test_wrong_parameters_are_reported(api, query):
    assert query.split("=")[0] in api(f"/api/matches?{query}", 400)["error"]


def test_stats(api):
    stats = api("/api/stats")

    assert stats["total"] == 6
    assert {"day": 0, "hour": 18, "matches": 1} in stats["hours"]
    assert stats["months"] == [{"month": 3, "matches": 6}]
    assert stats["rivals"] == [{"players": ["ac/dc", "bolek"], "matches": 6}]


@pytest.mark.parametrize("url", ["/api/players/nikt", "/api/matches/999", "/api/nie-ma"])
def test_not_found_is_json(api, url):
    assert api(url, 404)["error"]


def test_nothing_secret_is_returned(api, test_client):
    for url in URLS:
        api(url)
        body = test_client.get(url).get_data(as_text=True)
        for secret in ("tajny-hash", "tajne-info", "password", "judge", "admin\":", "creator"):
            assert secret not in body, url


def test_openapi_lists_exactly_the_real_addresses(app, api):
    spec = api("/api/openapi.json")
    rules = {rule.rule for rule in app.url_map.iter_rules() if rule.endpoint.startswith("api.")}
    rules -= {"/api", "/api/openapi.json"}

    assert set(spec["paths"]) == {r.replace("<path:nick>", "{nick}").replace("<int:match_id>", "{id}") for r in rules}


def test_openapi_describes_real_responses(api):
    spec = api("/api/openapi.json")

    def check(schema, value):
        if "$ref" in schema:
            schema = spec["components"]["schemas"][schema["$ref"].split("/")[-1]]
        if schema["type"] == "object":
            assert set(schema["properties"]) == set(value)
            for key, item in schema["properties"].items():
                check(item, value[key])
        elif schema["type"] == "array":
            assert value
            check(schema["items"], value[0])

    for path, url in zip(spec["paths"], URLS, strict=True):
        content = spec["paths"][path]["get"]["responses"]["200"]["content"]["application/json"]
        check(content["schema"], api(url))
        check(content["schema"], content["example"])


def test_docs_page_lists_all_addresses(api, test_client):
    page = test_client.get("/api").get_data(as_text=True)

    assert all(path in page for path in api("/api/openapi.json")["paths"])


def test_docs_examples_keep_field_order(api, test_client):
    page = test_client.get("/api").get_data(as_text=True)

    assert page.index('"id": 3') < page.index('"nick": "suchix"') < page.index('"elo": 1075.8')
