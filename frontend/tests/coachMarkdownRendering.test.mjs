import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

test("coach messages use safe Markdown rendering instead of raw text output", async () => {
  const source = await readFile(new URL("../components/CoachChat.tsx", import.meta.url), "utf8");
  const packageJson = JSON.parse(
    await readFile(new URL("../package.json", import.meta.url), "utf8"),
  );

  assert.match(source, /import ReactMarkdown from "react-markdown"/);
  assert.match(source, /remarkPlugins=\{\[remarkGfm\]\}/);
  assert.match(source, /<MarkdownContent content=\{message\.content\} \/>/);
  assert.doesNotMatch(source, /dangerouslySetInnerHTML/);
  assert.ok(packageJson.dependencies["react-markdown"]);
  assert.ok(packageJson.dependencies["remark-gfm"]);
});
