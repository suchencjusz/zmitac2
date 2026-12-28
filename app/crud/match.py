from datetime import datetime, timedelta

from crud import commit_or_flush
from models.models import Match
from schemas.schemas import MatchCreate, MatchOut


def create_match(db, match: MatchCreate, commit=True):
    db_match = Match(
        date=match.date,
        is_ranked=match.is_ranked,
        additional_info=match.additional_info,
        game_mode_id=match.game_mode_id,
        creator_id=match.creator_id,
    )

    db.add(db_match)
    commit_or_flush(db, db_match, commit)
    return db_match


def get_match_by_id(db, match_id: int) -> MatchOut | None:
    db_match = db.query(Match).filter(Match.id == match_id).first()

    if db_match:
        return MatchOut(
            id=db_match.id,
            date=db_match.date,
            is_ranked=db_match.is_ranked,
            additional_info=db_match.additional_info,
            game_mode_id=db_match.game_mode_id,
            creator_id=db_match.creator_id,
        )
    return None


def get_last_match(db) -> MatchOut | None:
    db_match = db.query(Match).order_by(Match.date.desc()).first()

    if db_match:
        return MatchOut(
            id=db_match.id,
            date=db_match.date,
            is_ranked=db_match.is_ranked,
            additional_info=db_match.additional_info,
            game_mode_id=db_match.game_mode_id,
            creator_id=db_match.creator_id,
        )
    return None


def get_all_matches(db):
    return db.query(Match).all()


def has_similar_match(db, date: datetime, players_ids: list[int]) -> bool:
    # ci sami gracze w odstepie do 5 minut, pewnie ktos wpisal ten sam mecz drugi raz
    margin = timedelta(minutes=5)
    matches = db.query(Match).filter(Match.date.between(date - margin, date + margin))
    return any({mp.player_id for mp in match.players} == set(players_ids) for match in matches)
