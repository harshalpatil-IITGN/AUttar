/** Push-to-talk: memory-only PCM capture, bounded by the API configuration. */
export class VoiceInput {
  private cancelCurrent: (() => void) | null = null
  cancel(): void { this.cancelCurrent?.(); this.cancelCurrent = null }

  async record(base: string, mode: string, status: (text: string) => void): Promise<string | null> {
    this.cancel()
    this.released = false
    const abort = new AbortController()
    let stream: MediaStream | null = null
    let context: AudioContext | null = null
    let processor: ScriptProcessorNode | null = null
    let source: MediaStreamAudioSourceNode | null = null
    let finish: (() => void) | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    const blocks: Float32Array[] = []
    const cleanup = () => {
      clearTimeout(timer)
      processor?.disconnect(); source?.disconnect()
      stream?.getTracks().forEach(track => track.stop())
      if (context && context.state !== 'closed') void context.close()
    }
    this.cancelCurrent = () => { abort.abort(); finish?.(); cleanup(); blocks.length = 0 }
    try {
      const response = await fetch(`${base}/v1/speech/config`, { signal: abort.signal })
      if (!response.ok) throw new Error()
      const config = await response.json()
      if (!config.enabled || !Number.isInteger(config.max_seconds) || config.max_seconds < 1 || config.max_seconds > 30) throw new Error()
      if (abort.signal.aborted || this.released) return null
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      if (abort.signal.aborted || this.released) return null
      context = new AudioContext()
      await context.resume()
      if (abort.signal.aborted || this.released) return null
      source = context.createMediaStreamSource(stream)
      processor = context.createScriptProcessor(4096, 1, 1)
      let count = 0
      const max = Math.floor(context.sampleRate * config.max_seconds)
      processor.onaudioprocess = event => {
        const input = event.inputBuffer.getChannelData(0)
        const length = Math.min(input.length, max - count)
        if (length > 0) { blocks.push(input.slice(0, length)); count += length }
        if (count >= max) finish?.()
      }
      source.connect(processor); processor.connect(context.destination)
      status(`Recording (up to ${config.max_seconds}s). Release to transcribe. Audio is sent to Sarvam.`)
      await new Promise<void>(resolve => { finish = resolve; this.stopRecording = resolve; timer = setTimeout(resolve, config.max_seconds * 1000) })
      const rate = context.sampleRate
      cleanup()
      if (abort.signal.aborted || this.released) return null
      const samples = new Float32Array(count)
      let offset = 0
      for (const block of blocks) { samples.set(block, offset); offset += block.length }
      blocks.length = 0
      const frames = Math.min(config.max_seconds * 16000, Math.floor(count * 16000 / rate))
      const wav = new ArrayBuffer(44 + frames * 2)
      const view = new DataView(wav)
      const word = (at: number, text: string) => [...text].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)))
      word(0, 'RIFF'); view.setUint32(4, 36 + frames * 2, true); word(8, 'WAVE'); word(12, 'fmt ')
      view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true)
      view.setUint32(24, 16000, true); view.setUint32(28, 32000, true); view.setUint16(32, 2, true)
      view.setUint16(34, 16, true); word(36, 'data'); view.setUint32(40, frames * 2, true)
      for (let i = 0; i < frames; i++) {
        const start = Math.floor(i * rate / 16000), end = Math.min(count, Math.floor((i + 1) * rate / 16000))
        let sum = 0
        for (let j = start; j < end; j++) sum += samples[j]
        view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, sum / Math.max(1, end - start))) * 32767, true)
      }
      samples.fill(0)
      status(config.fixture ? 'Transcribing synthetic fixture...' : 'Transcribing...')
      const result = await fetch(`${base}/v1/speech/transcriptions?output_mode=${mode}`, {
        method: 'POST', headers: { 'Content-Type': 'audio/wav' }, body: wav, signal: abort.signal,
      })
      if (!result.ok) throw new Error()
      const data = await result.json()
      if (typeof data.text !== 'string') throw new Error()
      return data.text
    } catch {
      if (!abort.signal.aborted) status('Voice input unavailable. Check microphone permission, API configuration or credits.')
      return null
    } finally { cleanup(); blocks.length = 0; this.cancelCurrent = null; this.stopRecording = null }
  }

  private released = false
  stop(): void { this.released = true; this.stopRecording?.() }
  private stopRecording: (() => void) | null = null
}
