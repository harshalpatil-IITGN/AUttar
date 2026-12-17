// Types for the v1 chat stream. They mirror contracts/chat-stream.schema.json
// and contracts/answer.schema.json. The contracts folder is the source of truth:
// if these ever disagree with it, the contract wins.

export const PATHS = ['ANSWER', 'GUIDE', 'CLARIFY', 'HAND_OFF', 'CANNOT_FIND'] as const
export type AnswerPath = (typeof PATHS)[number]

export const LOCALES = ['en', 'hi', 'hinglish'] as const
export type Locale = (typeof LOCALES)[number]

export interface CitedText {
  text: string
  source_ids: string[]
}

export interface Answer {
  fixture: boolean
  verified: true
  path: AnswerPath
  language: Locale
  claims: CitedText[]
  options?: CitedText[]
  handoff_channel?: CitedText
  confidence: number
  notice?: string
}

export interface Source {
  id: string
  url: string
  title: string
  section_anchor: string
}

export type ChatEvent =
  | { event: 'status'; data: { fixture: boolean; stage: 'checking_sources' | 'verified' } }
  | { event: 'answer'; data: Answer }
  | { event: 'sources'; data: { fixture: boolean; sources: Source[] } }
  | { event: 'followups'; data: { fixture: boolean; followups: string[] } }
  | { event: 'done'; data: { fixture: boolean; outcome: 'ok' } | { fixture: boolean; outcome: 'error'; code: string } }

export interface ChatRequest {
  message: string
  locale: Locale
  session_id?: string
}

export function isLocale(value: unknown): value is Locale {
  return typeof value === 'string' && (LOCALES as readonly string[]).includes(value)
}

export function isPath(value: unknown): value is AnswerPath {
  return typeof value === 'string' && (PATHS as readonly string[]).includes(value)
}
