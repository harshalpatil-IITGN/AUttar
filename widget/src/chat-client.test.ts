import { describe, expect, it } from 'vitest'
import { ChatError, collectVerified, sourceHref, streamChat, toView } from './chat-client'

// Byte-for-byte copies of what the fixture API (backend/app/mock.py) streams.
const SOURCE_ID = 'b0d0b67b457de5fa600168dc1a5e50a6332b8da4#1'
const frame = (event: string, data: unknown) => `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
const checking = frame('status', { fixture: true, stage: 'checking_sources' })
const verified = frame('status', { fixture: true, stage: 'verified' })
const done = frame('done', { fixture: true, outcome: 'ok' })
const answerStream = [
  checking,
  verified,
  frame('answer', {
    fixture: true, verified: true, path: 'ANSWER', language: 'en', confidence: 0.9,
    claims: [{ text: 'The sample savings account has a monthly statement.', source_ids: [SOURCE_ID] }],
  }),
  frame('sources', {
    fixture: true,
    sources: [{ id: SOURCE_ID, url: 'https://au-example.invalid/savings', title: 'Fixture savings account', section_anchor: 'overview' }],
  }),
  frame('followups', { fixture: true, followups: ['What does the fixture say about the other product?'] }),
  done,
].join('')
const refusalStream = [
  checking,
  verified,
  frame('answer', {
    fixture: true, verified: true, path: 'CANNOT_FIND', language: 'en', claims: [], confidence: 0,
    notice: 'The sample pages do not cover this question.',
  }),
  frame('sources', { fixture: true, sources: [] }),
  frame('followups', { fixture: true, followups: [] }),
  done,
].join('')

interface Call { url: string; init: RequestInit }

/** A fetch stand-in that streams `body` in small chunks, like a real network. */
function fakeFetch(body: string, calls: Call[] = [], status = 200, chunkSize = 7): typeof fetch {
  return async (url, init) => {
    calls.push({ url: String(url), init: init ?? {} })
    const bytes = new TextEncoder().encode(body)
    let offset = 0
    const stream = new ReadableStream<Uint8Array>({
      pull(controller) {
        if (init?.signal?.aborted) return controller.error(new DOMException('Aborted', 'AbortError'))
        if (offset >= bytes.length) return controller.close()
        controller.enqueue(bytes.slice(offset, offset + chunkSize))
        offset += chunkSize
      },
    })
    return new Response(stream, { status, headers: { 'Content-Type': 'text/event-stream' } })
  }
}

const run = (body: string, options: Parameters<typeof streamChat>[1] = {}, stages: string[] = []) =>
  collectVerified(
    streamChat({ message: 'What does the fixture say?', locale: 'en' }, { fetchImpl: fakeFetch(body), ...options }),
    (stage) => stages.push(stage),
  )

describe('streamChat request', () => {
  it('posts {message, locale} and sends the mock path header only when set', async () => {
    const calls: Call[] = []
    await run(answerStream, { fetchImpl: fakeFetch(answerStream, calls), mockPath: 'ANSWER' })
    await run(answerStream, { fetchImpl: fakeFetch(answerStream, calls) })
    expect(calls[0].url).toBe('/v1/chat')
    expect(calls[0].init.method).toBe('POST')
    expect(JSON.parse(String(calls[0].init.body))).toEqual({ message: 'What does the fixture say?', locale: 'en' })
    expect((calls[0].init.headers as Record<string, string>)['X-AUttar-Mock-Path']).toBe('ANSWER')
    expect(calls[1].init.headers).not.toHaveProperty('X-AUttar-Mock-Path')
  })

  it('reports an HTTP error status', async () => {
    await expect(run('', { fetchImpl: fakeFetch('', [], 422) })).rejects.toMatchObject({ code: 'http_422' })
  })
})

describe('verify-before-reveal', () => {
  it('reveals a cited answer only after done, with the source title joined', async () => {
    const stages: string[] = []
    const view = toView(await run(answerStream, {}, stages))
    expect(stages).toEqual(['checking_sources', 'verified'])
    expect(view.path).toBe('ANSWER')
    expect(view.items).toHaveLength(1)
    expect(view.items[0].text).toBe('The sample savings account has a monthly statement.')
    expect(view.items[0].sources.map((source) => source.title)).toEqual(['Fixture savings account'])
    expect(sourceHref(view.items[0].sources[0])).toBe('https://au-example.invalid/savings#overview')
    expect(view.followups).toEqual(['What does the fixture say about the other product?'])
  })

  it('shows a refusal notice with no source links', async () => {
    const view = toView(await run(refusalStream))
    expect(view.path).toBe('CANNOT_FIND')
    expect(view.notice).toBe('The sample pages do not cover this question.')
    expect(view.items).toEqual([])
  })

  it('reveals nothing when done reports an error', async () => {
    const body = checking + frame('done', { fixture: true, outcome: 'error', code: 'verification_failed' })
    await expect(run(body)).rejects.toMatchObject({ code: 'verification_failed' })
  })

  it('discards the partial answer when the stream stops before done', async () => {
    const cut = answerStream.slice(0, answerStream.indexOf('event: done'))
    await expect(run(cut)).rejects.toMatchObject({ code: 'stream_ended_early' })
  })

  it('rejects an answer whose citation does not match any source', async () => {
    const broken = answerStream.replace(`"id":"${SOURCE_ID}"`, `"id":"${'0'.repeat(40)}#1"`)
    await expect(run(broken).then(toView)).rejects.toMatchObject({ code: 'unresolved_source' })
  })

  it('rejects a source link that is not https', async () => {
    const unsafe = answerStream.replace('https://au-example.invalid/savings', 'javascript:alert(1)')
    await expect(run(unsafe).then(toView)).rejects.toMatchObject({ code: 'unsafe_source_url' })
  })

  it('rejects an answer that is not marked verified', async () => {
    const unverified = answerStream.replace('"verified":true', '"verified":false')
    await expect(run(unverified)).rejects.toBeInstanceOf(ChatError)
  })

  it('stops with an AbortError on Cancel and reveals nothing', async () => {
    const controller = new AbortController()
    const pending = collectVerified(
      streamChat(
        { message: 'q', locale: 'en' },
        { fetchImpl: fakeFetch(answerStream), signal: controller.signal },
      ),
      () => controller.abort(), // cancel as soon as the first status arrives
    )
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })
})
