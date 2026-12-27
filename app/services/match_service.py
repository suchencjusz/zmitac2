from crud.match import create_match, get_match_by_id
from crud.match_player import create_match_player, get_match_players_elo_changes_by_match_id
from crud.player import get_player_by_id, update_player_elo
from models.models import Match
from schemas.schemas import MatchCreate, MatchOut, MatchPlayerCreate, MatchPlayerOut
from services.elo_service import EloService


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
    def process_match(db, match_data: MatchCreate):
        try:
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

            # 6. Commituj WSZYSTKIE zmiany naraz
            db.commit()
            return match_record

        except Exception as e:
            # Wycofaj wszystkie zmiany w przypadku błędu
            db.rollback()
            raise e

    @staticmethod
    def delete_last_match(db, match_id: int) -> bool:
        # tylko ostatnio dodany mecz, wtedy wystarczy odjac zmiany ELO bez przeliczania reszty
        match = db.query(Match).order_by(Match.id.desc()).first()

        if match is None or match.id != match_id:
            return False

        for match_player in match.players:
            match_player.player.elo -= match_player.elo_change
            db.delete(match_player)

        db.delete(match)
        db.commit()
        return True
