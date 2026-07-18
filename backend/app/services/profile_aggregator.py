from collections import Counter, defaultdict

from app.db.repository import StoredGame
from app.models.profile_schemas import GamePhase, PlayerProfile, DailyMetrics
from app.models.schemas import MistakeCategory

# Phase boundaries by full-move number (simple MVP heuristic).
OPENING_MAX_MOVE = 10
MIDDLEGAME_MAX_MOVE = 40


def _phase_for_move(move_number: int) -> GamePhase:
    if move_number <= OPENING_MAX_MOVE:
        return GamePhase.OPENING
    if move_number <= MIDDLEGAME_MAX_MOVE:
        return GamePhase.MIDDLEGAME
    return GamePhase.ENDGAME


def _player_move_count(pgn_text: str, player_color: str) -> int:
    """Estimate how many moves the player made (used as rate denominator)."""
    import io

    import chess.pgn

    game = chess.pgn.read_game(io.StringIO(pgn_text))
    if game is None:
        return 0
    ply_count = len(list(game.mainline_moves()))
    if player_color == "white":
        return (ply_count + 1) // 2
    return ply_count // 2


def _is_player_win(game: StoredGame) -> bool:
    result = game.summary.result
    if result == "1-0":
        return game.player_color == "white"
    if result == "0-1":
        return game.player_color == "black"
    return False


def _calculate_error_trend(games: list[StoredGame]) -> list[DailyMetrics]:
    games_by_day = defaultdict(list)
    for game in games:
        # created_at is an ISO format string like "2026-06-28T17:48:27-05:00"
        date_str = game.created_at.split("T")[0]
        games_by_day[date_str].append(game)

    trend = []
    for date_str in sorted(games_by_day.keys()):
        day_games = games_by_day[date_str]
        total_inaccuracy = 0
        total_blunder = 0
        total_mistake = 0

        for g in day_games:
            for issue in g.issues:
                if issue.category == MistakeCategory.INACCURACY:
                    total_inaccuracy += 1
                elif issue.category == MistakeCategory.MISTAKE:
                    total_mistake += 1
                elif issue.category == MistakeCategory.BLUNDER:
                    total_blunder += 1

        n = len(day_games)
        trend.append(
            DailyMetrics(
                date=date_str,
                avg_inaccuracy=round(total_inaccuracy / n, 2),
                avg_blunder=round(total_blunder / n, 2),
                avg_mistake=round(total_mistake / n, 2),
                total_games=n,
            )
        )
    return trend


def build_player_profile(games: list[StoredGame]) -> PlayerProfile:
    if not games:
        return PlayerProfile(
            total_games=0,
            spectacular_moves=0,
            win_rate=0.0,
            avg_centipawn_loss=0.0,
            blunder_rate=0.0,
            mistake_rate=0.0,
            inaccuracy_rate=0.0,
            most_common_phase_of_loss=GamePhase.MIDDLEGAME,
            common_patterns=["No games stored yet — analyze PGNs with a user ID to build your profile."],
            strengths=[],
            weaknesses=[],
            error_trend=[],
        )

    total_player_moves = 0
    total_centipawn_loss = 0
    spectacular_moves = 0
    wins = 0
    category_counts: Counter[MistakeCategory] = Counter()
    phase_counts: Counter[GamePhase] = Counter()

    for game in games:
        moves = _player_move_count(game.pgn_text, game.player_color)
        total_player_moves += moves
        spectacular_moves += len(game.highlights)
        if _is_player_win(game):
            wins += 1

        for issue in game.issues:
            total_centipawn_loss += issue.centipawn_loss
            category_counts[issue.category] += 1
            phase_counts[_phase_for_move(issue.move_number)] += 1

    if total_player_moves == 0:
        total_player_moves = 1

    blunder_rate = category_counts[MistakeCategory.BLUNDER] / total_player_moves
    mistake_rate = category_counts[MistakeCategory.MISTAKE] / total_player_moves
    inaccuracy_rate = category_counts[MistakeCategory.INACCURACY] / total_player_moves
    avg_centipawn_loss = total_centipawn_loss / total_player_moves

    if phase_counts:
        most_common_phase = phase_counts.most_common(1)[0][0]
    else:
        most_common_phase = GamePhase.MIDDLEGAME

    common_patterns = _detect_patterns(
        games=games,
        phase_counts=phase_counts,
        category_counts=category_counts,
        blunder_rate=blunder_rate,
        mistake_rate=mistake_rate,
        inaccuracy_rate=inaccuracy_rate,
        avg_centipawn_loss=avg_centipawn_loss,
        most_common_phase=most_common_phase,
    )
    strengths, weaknesses = _derive_strengths_weaknesses(
        blunder_rate=blunder_rate,
        mistake_rate=mistake_rate,
        inaccuracy_rate=inaccuracy_rate,
        avg_centipawn_loss=avg_centipawn_loss,
        most_common_phase=most_common_phase,
        total_games=len(games),
    )

    error_trend = _calculate_error_trend(games)

    return PlayerProfile(
        total_games=len(games),
        spectacular_moves=spectacular_moves,
        win_rate=round(wins / len(games), 4),
        avg_centipawn_loss=round(avg_centipawn_loss, 1),
        blunder_rate=round(blunder_rate, 4),
        mistake_rate=round(mistake_rate, 4),
        inaccuracy_rate=round(inaccuracy_rate, 4),
        most_common_phase_of_loss=most_common_phase,
        common_patterns=common_patterns,
        strengths=strengths,
        weaknesses=weaknesses,
        error_trend=error_trend,
    )


def _phase_share(phase_counts: Counter[GamePhase], phase: GamePhase, total_issues: int) -> float:
    if total_issues == 0:
        return 0.0
    return phase_counts[phase] / total_issues


def _detect_patterns(
    *,
    games: list[StoredGame],
    phase_counts: Counter[GamePhase],
    category_counts: Counter[MistakeCategory],
    blunder_rate: float,
    mistake_rate: float,
    inaccuracy_rate: float,
    avg_centipawn_loss: float,
    most_common_phase: GamePhase,
) -> list[str]:
    patterns: list[str] = []
    total_issues = sum(category_counts.values())

    if total_issues == 0:
        patterns.append("No classified inaccuracies, mistakes, or blunders across stored games.")
        return patterns

    opening_share = _phase_share(phase_counts, GamePhase.OPENING, total_issues)
    middlegame_share = _phase_share(phase_counts, GamePhase.MIDDLEGAME, total_issues)
    endgame_share = _phase_share(phase_counts, GamePhase.ENDGAME, total_issues)

    if opening_share >= 0.4:
        patterns.append("Losses cluster in the opening (moves 1–10).")
    if middlegame_share >= 0.4:
        patterns.append("Losses cluster in the middlegame (moves 11–40).")
    if endgame_share >= 0.4:
        patterns.append("Losses cluster in the endgame (move 41+).")

    if blunder_rate >= 0.04:
        patterns.append("Blunders appear regularly across your games.")
    if mistake_rate >= 0.06:
        patterns.append("Mistakes are a recurring source of evaluation drop.")
    if inaccuracy_rate >= 0.1:
        patterns.append("Inaccuracies add up frequently between sharper errors.")

    if avg_centipawn_loss >= 25:
        patterns.append("Average centipawn loss per move is elevated across your archive.")

    dominant = category_counts.most_common(1)[0]
    if dominant[1] / total_issues >= 0.5:
        category_labels = {
            MistakeCategory.INACCURACY: "inaccuracies",
            MistakeCategory.MISTAKE: "mistakes",
            MistakeCategory.BLUNDER: "blunders",
        }
        label = category_labels[dominant[0]]
        patterns.append(f"Most flagged errors are {label} ({dominant[1]} of {total_issues} issues).")

    colors = Counter(game.player_color for game in games)
    if len(colors) == 1:
        only = next(iter(colors))
        patterns.append(f"Profile built entirely from games as {only}.")

    if not patterns:
        patterns.append(
            f"Errors are spread across phases; largest share is the {most_common_phase.value}."
        )

    return patterns


def _derive_strengths_weaknesses(
    *,
    blunder_rate: float,
    mistake_rate: float,
    inaccuracy_rate: float,
    avg_centipawn_loss: float,
    most_common_phase: GamePhase,
    total_games: int,
) -> tuple[list[str], list[str]]:
    strengths: list[str] = []
    weaknesses: list[str] = []

    if blunder_rate < 0.02:
        strengths.append("Blunders are relatively rare across your stored games.")
    elif blunder_rate >= 0.04:
        weaknesses.append("Blunder rate is high! Review tactics and calculation under time pressure.")

    if mistake_rate < 0.04:
        strengths.append("You avoid large mistakes more consistently than typical club-level patterns.")
    elif mistake_rate >= 0.06:
        weaknesses.append("Mistakes occur often enough to swing many games.")

    if inaccuracy_rate < 0.08:
        strengths.append("Inaccuracies are kept under control between sharper errors.")
    elif inaccuracy_rate >= 0.1:
        weaknesses.append("Small inaccuracies accumulate and drag down positions.")

    if avg_centipawn_loss < 15:
        strengths.append("Low average centipawn loss per move across your archive.")
    elif avg_centipawn_loss >= 25:
        weaknesses.append("Average evaluation drop per move is high across stored games.")

    if most_common_phase == GamePhase.OPENING:
        weaknesses.append("Opening phase is where most losses are detected — review early plans.")
    elif most_common_phase == GamePhase.ENDGAME:
        weaknesses.append("Endgame phase shows the most losses — technique under pressure may need work.")
    elif most_common_phase == GamePhase.MIDDLEGAME:
        if not any("middlegame" in w.lower() for w in weaknesses):
            weaknesses.append("Middlegame is your most common loss phase — check tactics and piece activity.")

    if total_games >= 5 and not weaknesses:
        strengths.append("Stable profile across multiple games with no dominant weakness signal.")

    if not strengths:
        strengths.append("Upload more games to sharpen strength detection.")

    return strengths, weaknesses
