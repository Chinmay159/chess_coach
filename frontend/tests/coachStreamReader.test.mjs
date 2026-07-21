import assert from "node:assert/strict";
import test from "node:test";

import { readTextStream } from "../lib/coachStreamReader.mjs";

test("coach stream reader delivers incremental chunks to the UI callback", async () => {
  const encoder = new TextEncoder();
  const chunks = ["**Main", " point**\n\n", "- Train forks"];
  const stream = new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  const response = new Response(stream);
  const received = [];

  await readTextStream(response, (chunk) => received.push(chunk));

  assert.deepEqual(received, chunks);
  assert.equal(received.join(""), "**Main point**\n\n- Train forks");
});

test("coach stream reader decodes server-sent events across network chunks", async () => {
  const encoder = new TextEncoder();
  const chunks = ['data: "**Main', ' point**"\n\ndata: "\\n\\n- Train forks"\n\n'];
  const stream = new ReadableStream({
    start(controller) {
      for (const chunk of chunks) {
        controller.enqueue(encoder.encode(chunk));
      }
      controller.close();
    },
  });
  const response = new Response(stream, {
    headers: { "Content-Type": "text/event-stream" },
  });
  const received = [];

  await readTextStream(response, (chunk) => received.push(chunk));

  assert.deepEqual(received, ["**Main point**", "\n\n- Train forks"]);
  assert.equal(received.join(""), "**Main point**\n\n- Train forks");
});
