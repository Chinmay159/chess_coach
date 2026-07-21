import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

test("play style dashboard explains percentages and tactical motif frequency", async () => {
  const source = await readFile(
    new URL("../components/BehaviorDashboard.tsx", import.meta.url),
    "utf8",
  );

  assert.match(source, /share of qualifying decisions/i);
  assert.match(source, /qualifying opportunities/i);
  assert.match(source, /Detected in \{formatRateLabel\(value\)\} of games/);
  assert.match(source, /Frequency only/);
  assert.doesNotMatch(source, /Confidence: \{formatConfidence\(state\.confidence\)\}/);
});

test("game-state behavior shows raw counts without confidence labels", async () => {
  const source = await readFile(
    new URL("../components/BehaviorDashboard.tsx", import.meta.url),
    "utf8",
  );

  assert.match(source, /\$\{choices\} of \$\{opportunities\}/);
  assert.match(source, /state\.simplification_opportunities >= 3/);
  assert.doesNotMatch(source, /Limited evidence/);
  assert.doesNotMatch(source, /Moderate evidence/);
  assert.doesNotMatch(source, /High evidence/);
  assert.doesNotMatch(source, /Confidence: \{formatConfidence\(state\.confidence\)\}/);
  assert.doesNotMatch(source, /not enough evidence yet to confidently describe/);
});
