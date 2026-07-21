from __future__ import annotations

from dataclasses import dataclass

from app.db.repository import StoredGame
from app.services.stockfish_analyzer import WINNING_CP


@dataclass(frozen=True)
class WinningPositionConversion:
    eligible_games: int
    converted_games: int
    failed_games: int

    @property
    def rate(self) -> float | None:
        if self.eligible_games == 0:
            return None
        return self.converted_games / self.eligible_games


def player_reached_clearly_winning_position(game: StoredGame) -> bool:
    return any(
        issue.eval_before_cp >= WINNING_CP or issue.eval_after_played_cp >= WINNING_CP
        for issue in game.issues
    )


def is_player_win(game: StoredGame) -> bool:
    if game.summary.result == "1-0":
        return game.player_color == "white"
    if game.summary.result == "0-1":
        return game.player_color == "black"
    return False


def calculate_winning_position_conversion(
    games: list[StoredGame],
) -> WinningPositionConversion:
    eligible_games = 0
    converted_games = 0

    for game in games:
        if not player_reached_clearly_winning_position(game):
            continue
        eligible_games += 1
        if is_player_win(game):
            converted_games += 1

    return WinningPositionConversion(
        eligible_games=eligible_games,
        converted_games=converted_games,
        failed_games=eligible_games - converted_games,
    )
