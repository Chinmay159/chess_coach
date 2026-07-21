export async function readTextStream(response, onChunk) {
  if (!response.body) {
    throw new Error("The AI Coach could not start a response stream.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const contentType = response.headers.get("content-type") ?? "";
  const useServerSentEvents = contentType.toLowerCase().includes("text/event-stream");
  let pending = "";

  function emitServerSentEvent(eventText) {
    const data = eventText
      .split(/\r?\n/)
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trimStart())
      .join("\n");

    if (!data || data === "[DONE]") {
      return;
    }

    try {
      onChunk(JSON.parse(data));
    } catch {
      onChunk(data);
    }
  }

  function handleText(text) {
    if (!useServerSentEvents) {
      onChunk(text);
      return;
    }

    pending += text;
    const events = pending.split(/\r?\n\r?\n/);
    pending = events.pop() ?? "";
    for (const eventText of events) {
      emitServerSentEvent(eventText);
    }
  }

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }
    handleText(decoder.decode(value, { stream: true }));
  }

  const finalChunk = decoder.decode();
  if (finalChunk) {
    handleText(finalChunk);
  }

  if (useServerSentEvents && pending.trim()) {
    emitServerSentEvent(pending);
  }
}
