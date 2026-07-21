function tacticLabel(tag) {
  return tag
    .split("_")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

function firstReasonValue(event, prefix) {
  const reason = event.evidence?.deterministic_reasons?.find((item) =>
    item.toLowerCase().startsWith(prefix.toLowerCase()),
  );
  if (!reason) {
    return null;
  }
  return reason.slice(prefix.length).trim();
}

function piecePhrase(piece, square) {
  if (!piece && !square) {
    return null;
  }
  if (!piece) {
    return square ?? null;
  }
  const color = piece === piece.toUpperCase() ? "white" : "black";
  const pieceName =
    {
      p: "pawn",
      n: "knight",
      b: "bishop",
      r: "rook",
      q: "queen",
      k: "king",
    }[piece.toLowerCase()] ?? "piece";
  return square ? `${color} ${pieceName} on ${square}` : `${color} ${pieceName}`;
}

function eventTargets(event, start = 1) {
  const targetPieces = event.involved_pieces?.slice(start) ?? [];
  const targetSquares =
    (event.involved_squares?.length ?? 0) >= (event.involved_pieces?.length ?? 0)
      ? event.involved_squares.slice(start)
      : [];
  const maxTargets = Math.max(targetPieces.length, targetSquares.length);

  return Array.from({ length: maxTargets })
    .map((_, index) => piecePhrase(targetPieces[index], targetSquares[index]) ?? targetSquares[index])
    .filter(Boolean)
    .join(" and ");
}

function consequencePhrase(event) {
  if (event.consequence?.forced_mate) {
    return "forcing mate";
  }
  if (event.consequence?.wins_piece && event.consequence?.creates_major_threat) {
    return "winning material with a major threat";
  }
  if (event.consequence?.wins_piece) {
    return "winning material";
  }
  if (event.consequence?.creates_major_threat) {
    return "creating a major threat";
  }
  if (event.consequence?.material_swing_cp != null) {
    return "gaining material";
  }
  return "earning a concrete tactical advantage";
}

function skewerRoles(event) {
  const pieces = event.involved_pieces ?? [];
  const squares = event.involved_squares ?? [];
  if (pieces.length < 3 || squares.length < 3) {
    return null;
  }

  const attackerPiece = pieces[0];
  const frontPiece = pieces[1];
  const rearPiece = pieces[2];
  const attackerSquare = squares.length >= 4 ? squares[1] : squares[0];
  const frontSquare = squares.length >= 4 ? squares[2] : squares[1];
  const rearSquare = squares.length >= 4 ? squares[3] : squares[2];

  if (!attackerSquare || !frontSquare || !rearSquare) {
    return null;
  }
  if (
    attackerSquare === frontSquare ||
    attackerSquare === rearSquare ||
    frontSquare === rearSquare
  ) {
    return null;
  }

  const attacker = piecePhrase(attackerPiece, attackerSquare);
  const front = piecePhrase(frontPiece, frontSquare);
  const rear = piecePhrase(rearPiece, rearSquare);
  if (!attacker || !front || !rear) {
    return null;
  }
  return { attacker, front, rear };
}

export function motifExplanation(event) {
  const [fromSquare, toSquare, thirdSquare] = event.involved_squares ?? [];
  const [firstPiece, secondPiece, thirdPiece] = event.involved_pieces ?? [];
  const mover = piecePhrase(firstPiece, toSquare ?? fromSquare);
  const targets = eventTargets(event);
  const result = consequencePhrase(event);

  if (event.motif === "fork" && mover && targets) {
    return `${mover} forks ${targets}, ${result}`;
  }
  if (event.motif === "sacrifice") {
    const sacrificed = piecePhrase(firstPiece, toSquare ?? fromSquare) ?? "the sacrificed piece";
    const captured = piecePhrase(secondPiece, toSquare) ?? "material";
    return `${sacrificed} is offered against ${captured}, ${result}`;
  }
  if (event.motif === "interference") {
    const blockedLine = firstReasonValue(event, "blocked line:");
    const lostDuty = firstReasonValue(event, "lost defensive responsibility:");
    const enabled = firstReasonValue(event, "expected tactical consequence:");
    if (blockedLine && lostDuty) {
      return `it blocks the ${blockedLine} line, removing ${lostDuty} and enabling ${enabled ?? result}`;
    }
    if (mover && targets) {
      return `${mover} blocks a sliding line to ${targets}, ${result}`;
    }
  }
  if (event.motif === "removal_of_defender") {
    const defender = piecePhrase(secondPiece, toSquare ?? fromSquare) ?? "the defender";
    const target = piecePhrase(thirdPiece, thirdSquare) ?? "the target";
    return `${defender} is neutralized, leaving ${target} vulnerable and ${result}`;
  }
  if (event.motif === "overload") {
    const defender = firstReasonValue(event, "overloaded defender:");
    const firstDuty = firstReasonValue(event, "first responsibility:");
    const lostDuty = firstReasonValue(event, "lost responsibility:");
    if (defender && firstDuty && lostDuty) {
      return `${defender} cannot maintain both ${firstDuty} and ${lostDuty}, so the tactic ${result}`;
    }
    const fallbackDefender = piecePhrase(secondPiece, fromSquare) ?? "one defender";
    return `${fallbackDefender} is overloaded and cannot keep every defensive duty, ${result}`;
  }
  if (event.motif === "trapped_piece") {
    const trapped = piecePhrase(secondPiece, thirdSquare ?? toSquare) ?? "the attacked piece";
    return `${trapped} has no safe escape, so the tactic ${result}`;
  }
  if (event.motif === "skewer") {
    const roles = skewerRoles(event);
    if (roles) {
      return `${roles.attacker} skewers ${roles.front}, forcing it to move and exposing ${roles.rear}, ${result}`;
    }
    return `the skewer forces a valuable piece to move and exposes material behind it, ${result}`;
  }
  if (event.motif === "discovered_attack" && mover && targets) {
    return `${mover} moves with tempo and opens an attack on ${targets}, ${result}`;
  }
  if (event.motif === "double_check" && mover) {
    return `${mover} gives double check, forcing the king and ${result}`;
  }
  if (event.motif === "promotion_tactic") {
    const promotionSquare = toSquare ?? event.involved_squares?.at(-1);
    return `the pawn reaches ${promotionSquare ?? "the promotion path"}, ${result}`;
  }
  if (event.note) {
    return event.note.replace(/\.$/, "");
  }
  if (mover && targets) {
    return `${mover} targets ${targets}, ${result}`;
  }
  return `the move creates a concrete ${tacticLabel(event.legacy_tag ?? event.motif).toLowerCase()} tactic`;
}

export function combinedExplanation(events) {
  const explanations = events.map(motifExplanation);
  const [first, ...rest] = explanations;
  if (!first) {
    return "This move creates a concrete tactical advantage.";
  }
  const sentence = [first, ...rest.map((item) => `while ${item}`)].join(" ");
  return `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}.`;
}
