import { describe, expect, it } from 'vitest'
import { displayQuestion } from './chat-panel'
import { groupCitations } from './chat-client'

describe('answer citations', () => {
  it('lists a page and a PDF once each and retains claim references', () => {
    const page = { id: 'page#1', url: 'https://example.com/accounts', title: 'Account page', section_anchor: 'eligibility' }
    const pdf = { id: 'pdf#1', url: 'https://example.com/fees.pdf', title: 'PDF document', section_anchor: '' }
    const result = groupCitations([
      { text: 'First statement', sources: [page] },
      { text: 'Second statement', sources: [{ ...page, id: 'page#2', section_anchor: 'documents' }, pdf] },
      { text: 'Third statement', sources: [{ ...pdf, id: 'pdf#2' }, pdf] },
    ])
    expect(result.sources).toEqual([
      { number: 1, title: 'Account page', href: page.url },
      { number: 2, title: 'PDF document', href: pdf.url },
    ])
    expect(result.references).toEqual([[1], [1, 2], [2]])
  })

  it('retains a shared section anchor and distinguishes PDFs with identical titles', () => {
    const source = { id: 'a', url: 'https://example.com/a.pdf', title: 'PDF document', section_anchor: 'page=2' }
    const result = groupCitations([
      { text: 'One', sources: [source] },
      { text: 'Two', sources: [{ ...source, id: 'b' }, { ...source, id: 'c', url: 'https://example.com/b.pdf' }] },
    ])
    expect(result.sources.map((entry) => entry.href)).toEqual([
      'https://example.com/a.pdf#page=2', 'https://example.com/b.pdf#page=2',
    ])
    expect(result.references).toEqual([[1], [1, 2]])
  })
})

describe('visible question privacy', () => {
  it('keeps a normal question readable', () => {
    expect(displayQuestion('Which debit card comes with this account?'))
      .toBe('Which debit card comes with this account?')
  })
  it('hides email, Unicode digits and separator-obfuscated numbers', () => {
    const visible = displayQuestion('Email test@example.invalid PIN １２\u200b３４ account 000-111-222')
    expect(visible).not.toContain('@')
    expect(visible).not.toMatch(/\p{Nd}/u)
    expect(visible).toContain('[hidden]')
  })
  it('retains public tenures and percentages while redacting unlabeled long identifiers', () => {
    expect(displayQuestion('Does a 1-year FD pay 10%?')).toBe('Does a 1-year FD pay 10%?')
    expect(displayQuestion('For ₹50,000 over 6 months')).toBe('For ₹50,000 over 6 months')
    expect(displayQuestion('My reference 1234-5678-9012')).not.toContain('1234')
  })
})
