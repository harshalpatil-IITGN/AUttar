import { describe, expect, it } from 'vitest'
import { SseParser } from './sse'

const bytes = (text: string) => new TextEncoder().encode(text)

describe('SseParser', () => {
  it('parses complete frames', () => {
    const parser = new SseParser()
    const frames = parser.push(bytes('event: status\ndata: {"a":1}\n\nevent: done\ndata: {"b":2}\n\n'))
    expect(frames).toEqual([
      { event: 'status', data: '{"a":1}' },
      { event: 'done', data: '{"b":2}' },
    ])
  })

  it('keeps an incomplete frame until the rest arrives', () => {
    const parser = new SseParser()
    expect(parser.push(bytes('event: answer\ndata: {"te'))).toEqual([])
    expect(parser.push(bytes('xt":"hi"}\n'))).toEqual([])
    expect(parser.push(bytes('\n'))).toEqual([{ event: 'answer', data: '{"text":"hi"}' }])
  })

  it('decodes a multi-byte character split across two chunks', () => {
    const encoded = bytes('event: answer\ndata: "बचत खाता"\n\n')
    const cut = encoded.indexOf(0xe0, 25) + 1 // inside a Devanagari character
    const parser = new SseParser()
    const first = parser.push(encoded.slice(0, cut))
    const second = parser.push(encoded.slice(cut))
    expect([...first, ...second]).toEqual([{ event: 'answer', data: '"बचत खाता"' }])
  })

  it('handles CRLF line endings, even when CR and LF arrive separately', () => {
    const parser = new SseParser()
    expect(parser.push(bytes('event: done\r\ndata: {}\r\n\r'))).toEqual([])
    expect(parser.push(bytes('\n'))).toEqual([{ event: 'done', data: '{}' }])
  })

  it('ignores comments and joins multi-line data', () => {
    const parser = new SseParser()
    expect(parser.push(bytes(': keep-alive\n\ndata: line one\ndata: line two\n\n'))).toEqual([
      { event: 'message', data: 'line one\nline two' },
    ])
  })

  it('drops a frame cut off at the end of the stream', () => {
    const parser = new SseParser()
    parser.push(bytes('event: done\ndata: {"outcome":"ok"}'))
    expect(parser.end()).toEqual([])
  })
})
