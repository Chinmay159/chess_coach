from collections import Counter, defaultdict
from typing import Optional

from app.db.repository import StoredGame
from app.models.profile_schemas import GamePhase, PlayerProfile, DailyMetrics
from app.models.schemas import MistakeCategory
from app.services.player_insights import build_player_insights

# Phase boundaries by full-move number (simple MVP heuristic).
OPENING_MAX_MOVE = 10
MIDDLEGAME_MAX_MOVE = 40
TACTIC_BLUNDER_WEAKNESS_RATE = 0.01
TACTIC_SEVERE_WEAKNESS_RATE = 0.02
TACTIC_WEAKNESS_MIN_COUNT = 2

TACTIC_LABELS = {
    "checkmate": "Checkmate",
    "fork": "Fork",
    "pin": "Pin",
    "skewer": "Skewer",
    "hanging_piece": "Hanging Piece",
    "back_rank_tactic": "Back-Rank Mate",
    "promotion_tactic": "Promotion Tactic",
    "sacrifice": "Sacrifice",
    "removal_of_defender": "Removal of the Defender",
    "interference": "Interference",
    "overload": "Overload",
    "discovered_attack": "Discovered Attack",
    "double_check": "Double Check",
    "trapped_piece": "Trapped Piece",
}

TACTIC_TAG_ALIASES = {
    "missed_fork": "fork",
    "missed_skewer": "skewer",
    "hung_piece": "hanging_piece",
}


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


def _normalize_tactic_tag(tag: str) -> str:
    return TACTIC_TAG_ALIASES.get(tag, tag)


def _mistake_label(tag: str) -> str:
    normalized = _normalize_tactic_tag(tag)
    return TACTIC_LABELS.get(normalized, normalized.replace("_", " ").title())


def _most_common_mistake(
    tactic_counts: Counter[str],
    category_counts: Counter[MistakeCategory],
) -> Optional[str]:
    if tactic_counts:
        tag, _count = tactic_counts.most_common(1)[0]
        return _mistake_label(tag)

    if category_counts:
        category, _count = category_counts.most_common(1)[0]
        return category.value.replace("_", " ").title()

    return None


def _tactic_weakness_message(
    tag: str,
    *,
    blunders: int,
    mistakes: int,
) -> str:
    severity = "blunder" if blunders > 0 else "miss"
    messages = {
        "fork": {
            "blunder": "Forks are costing you material. Before every move, do a quick two-target scan: can a knight, queen, bishop, rook, or pawn attack two important pieces after you move?",
            "miss": "Fork opportunities are slipping by. When you have a check or capture available, pause to see whether the same move also attacks a queen, rook, or loose minor piece.",
        },
        "checkmate": {
            "blunder": "Mate threats are deciding games against you. Before choosing a plan, list the opponent's forcing checks and confirm your king has an escape square or a defender.",
            "miss": "Forced mates are being missed. When the enemy king is exposed, check candidate moves in this order: checks first, then captures, then threats.",
        },
        "pin": {
            "blunder": "Pins are causing material loss. Before moving a pinned piece, ask exactly what sits behind it and whether moving exposes your king, queen, or rook.",
            "miss": "Pin chances are being missed. Look down open files and diagonals for enemy pieces stuck in front of a king, queen, or rook.",
        },
        "skewer": {
            "blunder": "Skewers are hurting your positions. Avoid lining up your king, queen, and rooks on open files or diagonals where a slider can chase the front piece away.",
            "miss": "Skewer chances are being missed. When a valuable enemy piece sits in front of another target, inspect rook, bishop, and queen lines before settling for a quieter move.",
        },
        "hanging_piece": {
            "blunder": "Loose pieces are turning into lost material. Count attackers and defenders before you move a piece onto a square or leave one behind.",
            "miss": "You are missing loose enemy pieces. After checks and captures, scan for opponent pieces with more attackers than defenders and take the free material when it is safe.",
        },
        "back_rank_tactic": {
            "blunder": "Back-rank mates are a real danger. Create luft for your king and watch rook or queen entries onto your first or eighth rank.",
            "miss": "Back-rank mate chances are being missed. When the enemy king is trapped by its own pawns, scan rook and queen checks on the back rank before anything else.",
        },
        "promotion_tactic": {
            "blunder": "Promotion tactics are deciding endgames against you. Track passed pawns on the seventh or second rank before making any quiet move.",
            "miss": "Promotion chances are slipping by. In pawn races and endgames, check immediate promotions and promotion-with-check before slower king moves.",
        },
        "sacrifice": {
            "blunder": "Sacrifice patterns are hurting you. Before accepting or allowing a sacrifice, calculate the forced follow-up: checks, recaptures, and exposed king lines.",
            "miss": "Sound sacrifices are being missed. When a capture appears to give up material, calculate whether the follow-up wins the king, queen, or decisive activity.",
        },
        "removal_of_defender": {
            "blunder": "Defenders are being removed from your position. Before recapturing or moving a guard, ask what piece it was protecting behind it.",
            "miss": "Removal-of-defender chances are being missed. Look for captures that eliminate a guard and leave a queen, rook, or minor piece vulnerable next.",
        },
        "interference": {
            "blunder": "Interference tactics are cutting off your defenders. When a line piece defends something important, watch for enemy moves that can block that line.",
            "miss": "Interference chances are being missed. Look for moves that place a piece between an enemy defender and the valuable piece or square it protects.",
        },
        "overload": {
            "blunder": "Overloaded defenders are breaking down in your positions. When one piece guards multiple valuables, check whether a forcing move can make one duty fail.",
            "miss": "Overload chances are being missed. Look for defenders that are protecting two important targets and calculate forcing captures against one of them.",
        },
        "discovered_attack": {
            "blunder": "Discovered attacks are catching you. Before your opponent moves a front piece, look at the bishop, rook, or queen line behind it.",
            "miss": "Discovered attacks are being missed. When one of your pieces sits in front of a bishop, rook, or queen, check whether moving it opens an attack.",
        },
        "double_check": {
            "blunder": "Double checks are creating decisive problems. Track pieces that can move with check while uncovering a second line to your king.",
            "miss": "Double-check chances are being missed. When you can move a front piece with check, see whether it also uncovers a bishop, rook, or queen check.",
        },
        "trapped_piece": {
            "blunder": "Trapped pieces are costing you material. Before moving a piece into enemy territory, check whether it will still have a safe retreat square after it gets attacked.",
            "miss": "Trapped-piece chances are being missed. When an enemy queen, rook, bishop, or knight has limited mobility, look for attacks that leave it with no safe escape.",
        },
    }
    fallback = {
        "blunder": f"{_mistake_label(tag)} tactics are becoming blunders. Add that pattern to your pre-move scan.",
        "miss": f"{_mistake_label(tag)} tactics show up often. Review those positions and build a specific recognition habit.",
    }
    return messages.get(tag, fallback)[severity]


def _tactic_strength_message(tag: str) -> str:
    messages = {
        "checkmate": "You are generally surviving mate threats well. Keep checking forcing checks and king escape squares before switching to material plans.",
        "fork": "You are handling fork patterns well. Keep scanning knight jumps and queen checks before leaving two valuable pieces exposed.",
        "pin": "You are managing pins well. Keep noticing which pieces are shielding more valuable targets before you move them.",
        "skewer": "You are avoiding skewer damage well. Keep your king, queen, and rooks from lining up on open files and diagonals.",
        "hanging_piece": "Your loose-piece awareness is a strength. Keep counting attackers and defenders before leaving pieces exposed.",
        "back_rank_tactic": "Your back-rank awareness is holding up. Keep making escape squares and watching rook or queen entries on the back rank.",
        "promotion_tactic": "You are handling promotion tactics well. Keep tracking passed pawns and promotion squares as soon as endgames simplify.",
        "sacrifice": "You are not being punished by sacrifice patterns often. Keep checking the opponent's forcing follow-up before grabbing material.",
        "removal_of_defender": "You are handling defender-removal patterns well. Keep noticing which pieces are guarding valuable targets before captures happen.",
        "interference": "You are handling interference patterns well. Keep tracking line defenders and the squares where their protection can be blocked.",
        "overload": "You are handling overload patterns well. Keep spotting defenders with too many important jobs before committing to captures.",
        "discovered_attack": "You are handling discovered attacks well. Keep noticing the slider behind the front piece before lines open.",
        "double_check": "You are handling double-check patterns well. Keep tracking discovered-check setups around your king.",
        "trapped_piece": "You are handling trapped-piece patterns well. Keep giving your pieces escape squares and noticing when enemy pieces have run out of safe moves.",
    }
    return messages.get(
        tag,
        f"{_mistake_label(tag)} patterns are not becoming major blunders. Keep using the same checking habit in those positions.",
    )


def build_player_profile(games: list[StoredGame]) -> PlayerProfile:
    if not games:
        return PlayerProfile(
            total_games=0,
            spectacular_moves=0,
            win_rate=0.0,
            most_common_mistake=None,
            avg_centipawn_loss=0.0,
            blunder_rate=0.0,
            mistake_rate=0.0,
            inaccuracy_rate=0.0,
            most_common_phase_of_loss=GamePhase.MIDDLEGAME,
            common_patterns=["No games stored yet — analyze PGNs with a user ID to build your profile."],
            strengths=[],
            weaknesses=[],
            strength_insights=[],
            weakness_insights=[],
            error_trend=[],
        )

    total_player_moves = 0
    total_centipawn_loss = 0
    spectacular_moves = 0
    wins = 0
    category_counts: Counter[MistakeCategory] = Counter()
    tactic_counts: Counter[str] = Counter()
    blunder_tactic_counts: Counter[str] = Counter()
    severe_tactic_counts: Counter[str] = Counter()
    phase_counts: Counter[GamePhase] = Counter()

    for game in games:
        moves = _player_move_count(game.pgn_text, game.player_color)
        total_player_moves += moves
        spectacular_moves += len(game.highlights)
        if _is_player_win(game):
            wins += 1

        if game.tactical_events:
            tactic_counts.update(event.motif for event in game.tactical_events)

        for issue in game.issues:
            total_centipawn_loss += issue.centipawn_loss
            category_counts[issue.category] += 1
            if game.tactical_events:
                normalized_tags = {
                    event.motif
                    for event in issue.tactical_events
                    if event.player_interaction != "found"
                }
            else:
                normalized_tags = {
                    _normalize_tactic_tag(tag)
                    for tag in issue.tactical_tags
                }
                tactic_counts.update(normalized_tags)
            if issue.category in (MistakeCategory.MISTAKE, MistakeCategory.BLUNDER):
                severe_tactic_counts.update(normalized_tags)
            if issue.category == MistakeCategory.BLUNDER:
                blunder_tactic_counts.update(normalized_tags)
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
        total_player_moves=total_player_moves,
        severe_tactic_counts=severe_tactic_counts,
        blunder_tactic_counts=blunder_tactic_counts,
        tactic_counts=tactic_counts,
    )

    error_trend = _calculate_error_trend(games)
    strength_insights, weakness_insights = build_player_insights(games)

    return PlayerProfile(
        total_games=len(games),
        spectacular_moves=spectacular_moves,
        win_rate=round(wins / len(games), 4),
        most_common_mistake=_most_common_mistake(tactic_counts, category_counts),
        avg_centipawn_loss=round(avg_centipawn_loss, 1),
        blunder_rate=round(blunder_rate, 4),
        mistake_rate=round(mistake_rate, 4),
        inaccuracy_rate=round(inaccuracy_rate, 4),
        most_common_phase_of_loss=most_common_phase,
        common_patterns=common_patterns,
        strengths=[
            f"{insight.pattern} {insight.evidence} {insight.recommendation}"
            for insight in strength_insights
        ]
        or strengths[:5],
        weaknesses=[
            f"{insight.pattern} {insight.evidence} {insight.recommendation}"
            for insight in weakness_insights
        ]
        or weaknesses[:5],
        strength_insights=strength_insights,
        weakness_insights=weakness_insights,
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
    total_player_moves: int,
    severe_tactic_counts: Counter[str],
    blunder_tactic_counts: Counter[str],
    tactic_counts: Counter[str],
) -> tuple[list[str], list[str]]:
    strengths: list[str] = []
    weaknesses: list[str] = []
    tactic_weaknesses_added = False
    tactic_weakness_tags: set[str] = set()

    for tag, severe_count in severe_tactic_counts.most_common():
        blunders = blunder_tactic_counts[tag]
        blunder_tactic_rate = blunders / total_player_moves
        severe_tactic_rate = severe_count / total_player_moves
        is_tactic_weakness = (
            blunders >= TACTIC_WEAKNESS_MIN_COUNT
            and blunder_tactic_rate >= TACTIC_BLUNDER_WEAKNESS_RATE
        ) or (
            severe_count >= TACTIC_WEAKNESS_MIN_COUNT
            and severe_tactic_rate >= TACTIC_SEVERE_WEAKNESS_RATE
        )
        if not is_tactic_weakness:
            continue
        weaknesses.append(
            _tactic_weakness_message(
                tag,
                blunders=blunders,
                mistakes=severe_count - blunders,
            )
        )
        tactic_weaknesses_added = True
        tactic_weakness_tags.add(tag)

    for tag, count in tactic_counts.most_common():
        if count <= 0 or tag in tactic_weakness_tags:
            continue
        strengths.append(_tactic_strength_message(tag))

    if blunder_rate < 0.02:
        strengths.append("Blunders are relatively rare across your stored games.")
    elif blunder_rate >= 0.04:
        if not tactic_weaknesses_added:
            weaknesses.append("Blunder rate is high! Review tactics and calculation under time pressure.")

    if mistake_rate < 0.04:
        strengths.append("You avoid large mistakes more consistently than typical club-level patterns.")
    elif mistake_rate >= 0.06:
        if not tactic_weaknesses_added:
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
        if total_games > 5:
            strengths.append(
                "No clear strength signal yet because analyzed games are dominated by tactical errors."
            )
        else:
            strengths.append("Upload more games to sharpen strength detection.")

    return strengths, weaknesses
