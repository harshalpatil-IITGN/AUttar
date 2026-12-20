// Talks to POST /v1/chat and turns the SSE stream into one verified result.
//
// Verify-before-reveal (contracts/README.md): the server sends `status` events
// first, then `answer`, `sources` and `followups`, then `done`. We hold the
// middle three in memory and only hand them to the UI when `done` reports
// `outcome: "ok"`. Anything else (an error outcome, a dropped connection, a
// Cancel, a citation that does not resolve) throws, and the partial data is
// thrown away with it.

import { SseParser, type SseFrame } from './sse'
import {
  isLocale,
  isPath,
  type Answer,
  type AnswerPath,
  type ChatEvent,
  type ChatRequest,
  type CitedText,
  type Locale,
  type Source,
} from './types'

export class ChatError extends Error {
  readonly code: string

  constructor(code: string) {
    super(code)
    this.name = 'ChatError'
    this.code = code
  }
}

export interface StreamOptions {
  /** Origin of the API. Empty means same origin (the Vite dev proxy forwards /v1). */
  apiBase?: string
  /** Fixture server only: which of the five paths the mock should return. */
  mockPath?: AnswerPath | null
  signal?: AbortSignal
  fetchImpl?: typeof fetch
}

/** Sends the question and yields each chat event as it arrives. */
export async function* streamChat(request: ChatRequest, options: StreamOptions = {}): AsyncGenerator<ChatEvent> {
  const { apiBase = '', mockPath = null, signal, fetchImpl = fetch } = options
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  }
  if (mockPath) headers['X-AUttar-Mock-Path'] = mockPath

  let response: Response
  try {
    response = await fetchImpl(`${apiBase}/v1/chat`, {
      method: 'POST',
      headers,
      body: JSON.stringify({ message: request.message, locale: request.locale, session_id: request.session_id }),
      signal,
    })
  } catch (error) {
    if (signal?.aborted) throw error
    throw new ChatError('network_error')
  }
  if (!response.ok) throw new ChatError(`http_${response.status}`)
  if (!response.body) throw new ChatError('empty_body')

  const reader = response.body.getReader()
  const parser = new SseParser()
  try {
    for (;;) {
      let chunk: ReadableStreamReadResult<Uint8Array>
      try {
        chunk = await reader.read()
      } catch (error) {
        if (signal?.aborted) throw error
        throw new ChatError('network_error')
      }
      const frames = chunk.done ? parser.end() : parser.push(chunk.value)
      for (const frame of frames) {
        const event = toEvent(frame)
        if (event) yield event
      }
      if (chunk.done) return
    }
  } finally {
    // Stops the download if we leave early (Cancel, error, or done).
    reader.cancel().catch(() => undefined)
  }
}

export interface VerifiedResult {
  answer: Answer
  sources: Source[]
  followups: string[]
}

/**
 * Reads the whole stream and returns the answer group only once `done` says ok.
 * `onStatus` fires for each status event so the UI can show "checking sources".
 */
export async function collectVerified(
  events: AsyncIterable<ChatEvent>,
  onStatus?: (stage: 'checking_sources' | 'verified') => void,
): Promise<VerifiedResult> {
  let verified = false
  let answer: Answer | null = null
  let sources: Source[] | null = null
  let followups: string[] = []

  for await (const item of events) {
    switch (item.event) {
      case 'status':
        if (item.data.stage === 'verified') verified = true
        onStatus?.(item.data.stage)
        break
      case 'answer':
        answer = item.data
        break
      case 'sources':
        sources = item.data.sources
        break
      case 'followups':
        followups = item.data.followups
        break
      case 'done':
        if (item.data.outcome !== 'ok') throw new ChatError(item.data.code)
        if (!verified || !answer || !sources) throw new ChatError('incomplete_answer')
        return { answer, sources, followups }
    }
  }
  throw new ChatError('stream_ended_early')
}

export interface CitedItem {
  text: string
  sources: Source[]
}

/** What the panel renders: plain text plus the source records each claim cites. */
export interface AnswerView {
  path: AnswerPath
  language: Locale
  fixture: boolean
  notice: string | null
  items: CitedItem[]
  followups: string[]
}

/**
 * Joins every cited source ID to its source record. If any ID does not resolve,
 * or a source URL is not https, the whole answer is rejected: we never show a
 * claim without its citation.
 */
export function toView(result: VerifiedResult): AnswerView {
  const { answer, sources, followups } = result
  const byId = new Map(sources.map((source) => [source.id, source]))
  const join = (cited: CitedText): CitedItem => ({
    text: cited.text,
    sources: cited.source_ids.map((id) => {
      const source = byId.get(id)
      if (!source) throw new ChatError('unresolved_source')
      if (!sourceHref(source)) throw new ChatError('unsafe_source_url')
      const url = new URL(source.url)
      if (!answer.fixture && (!['www.au.bank.in', 'au.bank.in', 'www.aubank.in', 'offers.au.bank.in'].includes(url.hostname) ||
          url.username || url.password || url.port && url.port !== '443')) throw new ChatError('unsafe_source_url')
      return source
    }),
  })

  let cited: CitedText[]
  switch (answer.path) {
    case 'CANNOT_FIND':
      // A refusal has no factual claims, so it never shows source links.
      cited = []
      break
    case 'CLARIFY':
      cited = [...answer.claims, ...(answer.options ?? [])]
      break
    case 'HAND_OFF':
      cited = answer.handoff_channel ? [...answer.claims, answer.handoff_channel] : answer.claims
      break
    default:
      cited = answer.claims
  }

  return {
    path: answer.path,
    language: answer.language,
    fixture: answer.fixture,
    notice: answer.notice ?? null,
    items: cited.map(join),
    followups,
  }
}

/** The link target for a source: its https URL, jumping to the cited section. */
export function sourceHref(source: Source): string | null {
  let url: URL
  try {
    url = new URL(source.url)
  } catch {
    return null
  }
  if (url.protocol !== 'https:') return null
  if (source.section_anchor) url.hash = source.section_anchor
  return url.href
}

/** Collect one link per page or PDF while retaining each claim's source numbers. */
export function groupCitations(items: CitedItem[]) {
  const byPage = new Map<string, { number: number; title: string; href: string }>()
  const references = items.map((item) => {
    const numbers = item.sources.map((source) => {
      const href = sourceHref(source)
      if (!href) throw new ChatError('unsafe_source_url')
      const page = new URL(href)
      page.hash = ''
      const existing = byPage.get(page.href)
      if (existing) {
        // Different sections of the same document share the canonical page link.
        if (existing.href !== href) existing.href = page.href
        return existing.number
      }
      const citation = { number: byPage.size + 1, title: source.title, href }
      byPage.set(page.href, citation)
      return citation.number
    })
    return [...new Set(numbers)]
  })
  return { sources: [...byPage.values()], references }
}

// ---- Runtime shape checks -------------------------------------------------
// TypeScript types vanish at runtime, so we check each event's shape before
// trusting it. A malformed event fails the request rather than half-rendering.

type Json = Record<string, unknown>

const isObject = (value: unknown): value is Json =>
  typeof value === 'object' && value !== null && !Array.isArray(value)
const isText = (value: unknown): value is string => typeof value === 'string' && value.length > 0
const isTextList = (value: unknown): value is string[] => Array.isArray(value) && value.every(isText)
const isCited = (value: unknown): value is CitedText =>
  isObject(value) && isText(value.text) && isTextList(value.source_ids) && value.source_ids.length > 0
const isCitedList = (value: unknown): value is CitedText[] => Array.isArray(value) && value.every(isCited)

function isAnswer(value: unknown): value is Answer {
  return (
    isObject(value) &&
    value.verified === true &&
    isPath(value.path) &&
    isLocale(value.language) &&
    typeof value.confidence === 'number' &&
    isCitedList(value.claims) &&
    (value.options === undefined || isCitedList(value.options)) &&
    (value.handoff_channel === undefined || isCited(value.handoff_channel)) &&
    (value.notice === undefined || isText(value.notice))
  )
}

function isSource(value: unknown): value is Source {
  return (
    isObject(value) &&
    isText(value.id) &&
    isText(value.url) &&
    isText(value.title) &&
    typeof value.section_anchor === 'string'
  )
}

export function savedTurn(value: unknown): { question: string; view: AnswerView } {
  if (!isObject(value) || !isText(value.question) || !isAnswer(value.answer) ||
      !Array.isArray(value.sources) || !value.sources.every(isSource) || !isTextList(value.followups)) {
    throw new ChatError('invalid_saved_turn')
  }
  return { question: value.question, view: toView({
    answer: value.answer, sources: value.sources, followups: value.followups,
  }) }
}

function toEvent(frame: SseFrame): ChatEvent | null {
  let data: unknown
  try {
    data = JSON.parse(frame.data)
  } catch {
    throw new ChatError('invalid_event')
  }
  if (!isObject(data)) throw new ChatError('invalid_event')
  const fixture = data.fixture === true

  switch (frame.event) {
    case 'status':
      if (data.stage === 'checking_sources' || data.stage === 'verified') {
        return { event: 'status', data: { fixture, stage: data.stage } }
      }
      break
    case 'answer':
      if (isAnswer(data)) return { event: 'answer', data }
      break
    case 'sources':
      if (Array.isArray(data.sources) && data.sources.every(isSource)) {
        return { event: 'sources', data: { fixture, sources: data.sources } }
      }
      break
    case 'followups':
      if (isTextList(data.followups)) return { event: 'followups', data: { fixture, followups: data.followups } }
      break
    case 'done':
      if (data.outcome === 'ok') return { event: 'done', data: { fixture, outcome: 'ok' } }
      if (data.outcome === 'error' && isText(data.code)) {
        return { event: 'done', data: { fixture, outcome: 'error', code: data.code } }
      }
      break
    default:
      return null // Unknown event names are ignored so newer servers stay compatible.
  }
  throw new ChatError('invalid_event')
}
