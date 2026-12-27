from datetime import datetime, timedelta

from crud.match import create_match, get_match_by_id
from crud.match_player import create_match_player, get_match_players_elo_changes_by_match_id
from crud.player import get_player_by_id, update_player_elo
from models.models import Match, MatchPlayer, Player
from schemas.schemas import MatchCreate, MatchOut, MatchPlayerCreate, MatchPlayerOut
from services.elo_service import EloService
from sqlalchemy.orm import joinedload
from utils.chart import BASE_ELO


class MatchService:
    #
    # logika meczowa, transkacja sql
    #

    @staticmethod
    def get_match_details_by_id(db, match_id: int) -> tuple[list[MatchPlayerOut] | None, MatchOut | None]:
        match_players_details = get_match_players_elo_changes_by_match_id(db, match_id)
        match_record = get_match_by_id(db, match_id)

        return match_players_details, match_record

    @staticmethod
    def has_later_ranked_matches(db, match: Match) -> bool:
        return db.query(Match.id).filter(Match.is_ranked, Match.date > match.date).first() is not None

    @staticmethod
    def recalculate_elo(db) -> None:
        # cale ELO od zera, w kolejnosci dat meczow (bez commit)
        for player in db.query(Player):
            player.elo = BASE_ELO

        matches = (
            db.query(Match)
            .filter(Match.is_ranked)
            .options(joinedload(Match.players).joinedload(MatchPlayer.player))
            .order_by(Match.date, Match.id)
            .all()
        )

        for match in matches:
            winners = [mp.player for mp in match.players if mp.is_winner]
            losers = [mp.player for mp in match.players if not mp.is_winner]
            winners_change, losers_change = EloService.calculate_elo_changes(winners, losers)
            changes = {player.id: change for player, change in winners_change + losers_change}

            for mp in match.players:
                mp.elo_change = changes[mp.player_id]
                mp.player.elo = max(mp.player.elo + mp.elo_change, 0.0)

    @staticmethod
    def process_match(db, match_data: MatchCreate, recalculate: bool = True):
        try:
            # minuta zapasu na rozjechane zegary
            if match_data.date > datetime.now() + timedelta(minutes=1):
                raise ValueError("Mecz nie może być z przyszłości")

            # 1. Walidacja - pobierz graczy
            winners = [get_player_by_id(db, pid) for pid in match_data.players_ids_winners]
            losers = [get_player_by_id(db, pid) for pid in match_data.players_ids_losers]

            if None in winners or None in losers:
                raise ValueError("Jeden lub więcej graczy nie istnieje w bazie")

            # 2. Oblicz zmiany ELO TYLKO dla meczy rankingowych
            if match_data.is_ranked:
                elo_changes = EloService.calculate_elo_changes(winners, losers)

                if elo_changes is None:
                    raise ValueError("Nie udało się obliczyć zmian ELO")

                winners_elos_change, losers_elos_change = elo_changes
            else:
                # Dla nierankingowych meczy, zmiana ELO = 0
                winners_elos_change = [(player, 0) for player in winners]
                losers_elos_change = [(player, 0) for player in losers]

            # 3. Utwórz rekord meczu (bez commit)
            match_record = create_match(db, match_data, commit=False)

            # 4. Aktualizuj ELO zwycięzców (bez commit)
            for player, elo_change in winners_elos_change:
                if match_data.is_ranked:
                    new_elo = player.elo + elo_change
                    update_player_elo(db, player, new_elo, commit=False)

                create_match_player(
                    db,
                    MatchPlayerCreate(
                        match_id=match_record.id,
                        player_id=player.id,
                        is_winner=True,
                        elo_change=elo_change,
                    ),
                    commit=False,
                )

            # 5. Aktualizuj ELO przegranych (bez commit)
            for player, elo_change in losers_elos_change:
                if match_data.is_ranked:
                    new_elo = player.elo + elo_change
                    update_player_elo(db, player, new_elo, commit=False)

                create_match_player(
                    db,
                    MatchPlayerCreate(
                        match_id=match_record.id,
                        player_id=player.id,
                        is_winner=False,
                        elo_change=elo_change,
                    ),
                    commit=False,
                )

            # 6. Mecz ze starsza data zmienia ELO w pozniejszych meczach
            if recalculate and match_data.is_ranked and MatchService.has_later_ranked_matches(db, match_record):
                MatchService.recalculate_elo(db)

            # 7. Commituj WSZYSTKIE zmiany naraz
            db.commit()
            return match_record

        except Exception as e:
            # Wycofaj wszystkie zmiany w przypadku błędu
            db.rollback()
            raise e

    @staticmethod
    def delete_last_match(db, match_id: int) -> bool:
        # tylko ostatnio dodany mecz; odjecie zmian ELO wystarczy, chyba ze sa mecze z pozniejsza data
        match = db.query(Match).order_by(Match.id.desc()).first()

        if match is None or match.id != match_id:
            return False

        for match_player in match.players:
            match_player.player.elo -= match_player.elo_change
            db.delete(match_player)

        recalculate = match.is_ranked and MatchService.has_later_ranked_matches(db, match)
        db.delete(match)
        if recalculate:
            MatchService.recalculate_elo(db)
        db.commit()
        return True
