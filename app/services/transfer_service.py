import json
import secrets
from datetime import datetime, timedelta

from models.models import GameMode, Match, MatchPlayer, Player
from pydantic import ValidationError
from schemas.schemas import MatchTransfer
from services.match_service import MatchService
from sqlalchemy.orm import joinedload
from werkzeug.security import generate_password_hash

FORMAT = {"format": "zmitac2", "version": 1}


def export_matches(db) -> dict:
    # od najstarszego id, zeby po imporcie kolejnosc dodania byla ta sama
    matches = (
        db.query(Match)
        .options(joinedload(Match.players).joinedload(MatchPlayer.player), joinedload(Match.game_mode))
        .order_by(Match.id)
    )
    nicks = {player.id: player.nick for player in db.query(Player)}

    return FORMAT | {
        "matches": [
            {
                "date": match.date.isoformat(),
                "is_ranked": match.is_ranked,
                "game_mode": match.game_mode.name,
                "additional_info": match.additional_info,
                "judge": nicks[match.creator_id],
                "winners": [mp.player.nick for mp in match.players if mp.is_winner],
                "losers": [mp.player.nick for mp in match.players if not mp.is_winner],
            }
            for match in matches
        ]
    }


def read_matches(content: bytes) -> list[MatchTransfer]:
    try:
        data = json.loads(content)
    except ValueError as e:
        raise ValueError("To nie jest poprawny plik JSON.") from e

    if not isinstance(data, dict) or {key: data.get(key) for key in FORMAT} != FORMAT:
        raise ValueError("To nie jest plik eksportu ZMiTAC 2.")
    if not isinstance(data.get("matches"), list):
        raise ValueError("W pliku nie ma listy meczy.")

    matches = []
    for number, item in enumerate(data["matches"], 1):
        try:
            match = MatchTransfer.model_validate(item)
        except ValidationError as e:
            field = ".".join(str(part) for part in e.errors()[0]["loc"]) or "cały wpis"
            raise ValueError(f"Błąd w meczu nr {number}: {field}.") from e

        nicks = match.winners + match.losers
        if len(match.winners) != len(match.losers) or len(set(nicks)) != len(nicks):
            raise ValueError(f"Błąd w meczu nr {number}: niepoprawne drużyny.")
        if match.date > datetime.now() + timedelta(minutes=1):
            raise ValueError(f"Błąd w meczu nr {number}: data z przyszłości.")
        matches.append(match)
    return matches


def import_matches(db, content: bytes) -> int:
    # najpierw sprawdzany jest caly plik, a commit jest jeden na koncu: wszystko albo nic
    matches = read_matches(content)
    players = {player.nick: player for player in db.query(Player)}
    modes = {mode.name: mode for mode in db.query(GameMode)}

    for match in matches:
        for nick in (match.judge, *match.winners, *match.losers):
            if nick not in players:
                password = generate_password_hash(secrets.token_urlsafe(16))
                players[nick] = Player(nick=nick, password=password)
                db.add(players[nick])
        if match.game_mode not in modes:
            modes[match.game_mode] = GameMode(name=match.game_mode)
            db.add(modes[match.game_mode])
    db.flush()  # nadaje id nowym graczom i trybom

    for match in matches:
        db_match = Match(
            date=match.date,
            is_ranked=match.is_ranked,
            additional_info=match.additional_info,
            game_mode_id=modes[match.game_mode].id,
            creator_id=players[match.judge].id,
        )
        db_match.players = [
            MatchPlayer(player_id=players[nick].id, is_winner=won, elo_change=0)
            for won, team in ((True, match.winners), (False, match.losers))
            for nick in team
        ]
        db.add(db_match)
        db.flush()  # id w kolejnosci z pliku

    MatchService.recalculate_elo(db)
    db.commit()
    return len(matches)
