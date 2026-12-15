import { describe, expect, it } from 'vitest'
import { displayQuestion } from './chat-panel'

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
})
