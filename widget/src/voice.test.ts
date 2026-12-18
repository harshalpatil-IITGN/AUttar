import { afterEach, describe, expect, it, vi } from 'vitest'
import { VoiceInput } from './voice'

afterEach(() => vi.unstubAllGlobals())

function setup(quiet = false, failure = false, maximum = 30) {
  const stop = vi.fn()
  const processor = { disconnect: vi.fn(), connect: vi.fn(), onaudioprocess: null as null | ((event: unknown) => void) }
  const context = { state: 'running', sampleRate: 16000, destination: {}, resume: async () => {}, close: async () => {}, createScriptProcessor: () => processor, createMediaStreamSource: () => ({ connect: vi.fn(), disconnect: vi.fn() }) }
  vi.stubGlobal('AudioContext', function () { return context })
  vi.stubGlobal('navigator', { mediaDevices: { getUserMedia: async () => {
    if (failure) throw new DOMException('denied', 'NotAllowedError')
    return { getTracks: () => [{ stop }] }
  } } })
  const fetcher = vi.fn(async (url: string) => new Response(JSON.stringify(url.endsWith('/config') ? {enabled:true,max_seconds:maximum} : {text:'Savings information',sensitive:false}), {status:200}))
  vi.stubGlobal('fetch', fetcher)
  const voice = new VoiceInput()
  let ready!: () => void
  const recording = new Promise<void>(resolve => { ready = resolve })
  const statuses: string[] = []
  const progress: [number, number][] = []
  const pending = voice.record('', 'transcribe', text => { statuses.push(text); if (text.startsWith('Recording')) ready() },
    (seconds, limit) => progress.push([seconds, limit]))
  const feed = () => processor.onaudioprocess?.({inputBuffer:{getChannelData:() => new Float32Array(16000).fill(quiet ? 0 : 0.1)}})
  return {voice, pending, recording, feed, fetcher, stop, statuses, progress}
}

describe('voice recording lifecycle', () => {
  it('transcribes on the second tap rather than discarding captured speech', async () => {
    const s = setup()
    await s.recording; s.feed(); s.voice.stop()
    expect(await s.pending).toBe('Savings information')
    expect(s.fetcher).toHaveBeenCalledTimes(2)
    expect(s.stop).toHaveBeenCalled()
    expect(s.progress).toEqual([[0, 30], [1, 30]])
  })
  it('automatically stops and transcribes at the configured recording limit', async () => {
    const s = setup(false, false, 2)
    await s.recording
    s.feed(); s.feed()
    expect(await s.pending).toBe('Savings information')
    expect(s.progress).toEqual([[0, 2], [1, 2], [2, 2]])
    expect(s.fetcher).toHaveBeenCalledTimes(2)
    expect(s.stop).toHaveBeenCalled()
  })
  it('stops preparation without capturing or submitting audio', async () => {
    const s = setup()
    s.voice.stop()
    expect(await s.pending).toBeNull()
    expect(s.fetcher).toHaveBeenCalledTimes(1)
  })
  it('rejects silence without a paid transcription request', async () => {
    const s = setup(true)
    await s.recording; s.feed(); s.voice.stop()
    expect(await s.pending).toBeNull()
    expect(s.fetcher).toHaveBeenCalledTimes(1)
    expect(s.statuses.at(-1)).toContain('No speech')
  })
  it('cancellation releases tracks without submitting speech', async () => {
    const s = setup()
    await s.recording; s.feed(); s.voice.cancel()
    expect(await s.pending).toBeNull()
    expect(s.fetcher).toHaveBeenCalledTimes(1)
    expect(s.stop).toHaveBeenCalled()
  })
  it('explains denied permissions', async () => {
    const s = setup(false, true)
    expect(await s.pending).toBeNull()
    expect(s.statuses.at(-1)).toContain('denied')
  })
})
