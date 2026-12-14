// A small Server-Sent Events (SSE) frame parser for a POST response.
//
// EventSource only supports GET, so for POST /v1/chat we read the body
// ourselves with response.body.getReader(). Network chunks can split a frame
// (or even a multi-byte UTF-8 character) anywhere, so the parser:
//   1. decodes bytes with TextDecoder in streaming mode, which holds back an
//      incomplete multi-byte character until the next chunk arrives, and
//   2. keeps any text after the last blank line as an incomplete frame for the
//      next read.
// Spec: https://html.spec.whatwg.org/multipage/server-sent-events.html

export interface SseFrame {
  event: string
  data: string
}

export class SseParser {
  private decoder = new TextDecoder('utf-8')
  private buffer = ''

  /** Feed one chunk of bytes. Returns every frame completed by this chunk. */
  push(chunk: Uint8Array): SseFrame[] {
    this.buffer += this.decoder.decode(chunk, { stream: true })
    return this.drain()
  }

  /**
   * Call once the stream ends. Returns any frames still complete in the buffer.
   * A trailing frame with no closing blank line was cut off, so it is dropped,
   * as the SSE spec says.
   */
  end(): SseFrame[] {
    this.buffer += this.decoder.decode()
    const frames = this.drain(true)
    this.buffer = ''
    return frames
  }

  private drain(final = false): SseFrame[] {
    // Normalise CRLF and lone CR line endings so one blank-line rule covers all.
    // A CR at the very end may be the first half of a CRLF split across two
    // chunks, so keep it as-is until the next chunk (or the end) decides.
    const heldCr = !final && this.buffer.endsWith('\r')
    const text = heldCr ? this.buffer.slice(0, -1) : this.buffer
    this.buffer = text.replace(/\r\n?/g, '\n') + (heldCr ? '\r' : '')
    const frames: SseFrame[] = []
    let boundary = this.buffer.indexOf('\n\n')
    while (boundary !== -1) {
      const frame = parseFrame(this.buffer.slice(0, boundary))
      if (frame) frames.push(frame)
      this.buffer = this.buffer.slice(boundary + 2)
      boundary = this.buffer.indexOf('\n\n')
    }
    return frames
  }
}

function parseFrame(block: string): SseFrame | null {
  let event = 'message'
  const data: string[] = []
  for (const line of block.split('\n')) {
    if (line === '' || line.startsWith(':')) continue // blank or comment line
    const colon = line.indexOf(':')
    const field = colon === -1 ? line : line.slice(0, colon)
    let value = colon === -1 ? '' : line.slice(colon + 1)
    if (value.startsWith(' ')) value = value.slice(1)
    if (field === 'event') event = value
    else if (field === 'data') data.push(value)
  }
  return data.length ? { event, data: data.join('\n') } : null
}
