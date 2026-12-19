// Reads one Studio turn from POST /api/chat/{id}: Server-Sent Events in the AI SDK's data-stream format,
// written by Pydantic AI on the server. No client library: each `data:` line is one JSON event.

export type StreamEvent = { type: string; [key: string]: any };

export async function streamTurn(
  chatId: number,
  messageId: string,
  text: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`/api/chat/${chatId}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify({
      trigger: 'submit-message',
      id: String(chatId),
      messages: [{ id: messageId, role: 'user', parts: [{ type: 'text', text }] }],
    }),
    signal,
  });
  if (res.status === 401 || res.status === 403) {
    window.location.reload();
    return;
  }
  if (!res.ok || !res.body) throw new Error(`${res.status}: ${await res.text()}`);
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += value;
    let cut: number;
    while ((cut = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      for (const line of block.split('\n')) {
        if (!line.startsWith('data:')) continue;
        const data = line.slice(5).trim();
        if (!data || data === '[DONE]') continue;
        try {
          onEvent(JSON.parse(data));
        } catch {
          /* a broken event is skipped; the turn is still stored on the server */
        }
      }
    }
  }
}
