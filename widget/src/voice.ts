/** Tap-to-talk: memory-only PCM capture, bounded by the API configuration. */
export class VoiceInput {
  private cancelCurrent: (() => void) | null = null
  private stopCurrent: (() => void) | null = null
  cancel(): void {
    const cancel = this.cancelCurrent
    this.cancelCurrent = null
    this.stopCurrent = null
    cancel?.()
  }

  async record(base: string, mode: string, status: (text: string) => void,
    progress: (seconds: number, limit: number) => void = () => {}): Promise<string | null> {
    this.cancel()
    const abort = new AbortController()
    let stream: MediaStream | null = null
    let context: AudioContext | null = null
    let processor: ScriptProcessorNode | null = null
    let source: MediaStreamAudioSourceNode | null = null
    let finish: (() => void) | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let cleaned = false
    const blocks: Float32Array[] = []
    const cleanup = () => {
      if (cleaned) return
      cleaned = true
      clearTimeout(timer)
      processor?.disconnect(); source?.disconnect()
      stream?.getTracks().forEach(track => track.stop())
      if (context && context.state !== 'closed') void context.close()
    }
    const cancel = () => { abort.abort(); finish?.(); cleanup(); blocks.length = 0 }
    this.cancelCurrent = cancel
    this.stopCurrent = () => {
      if (finish) finish()
      else cancel()
    }
    let timedOut = false
    const deadline = setTimeout(() => { timedOut = true; abort.abort(); finish?.(); cleanup() }, 90000)
    const untilAborted = <T>(promise: Promise<T>): Promise<T> => new Promise((resolve, reject) => {
      const cancelled = () => reject(new DOMException('cancelled', 'AbortError'))
      if (abort.signal.aborted) { cancelled(); return }
      abort.signal.addEventListener('abort', cancelled, { once: true })
      promise.then(resolve, reject).finally(() => abort.signal.removeEventListener('abort', cancelled))
    })
    status('Preparing microphone. Allow access if prompted.')
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported')
      // Create/resume inside the user's gesture, before any network await.
      context = new AudioContext()
      const resumed = context.resume()
      void resumed.catch(() => {})
      const response = await fetch(`${base}/v1/speech/config`, { signal: abort.signal })
      if (!response.ok) throw new Error('config')
      const config = await response.json()
      if (!config.enabled) throw new Error('disabled')
      if (!Number.isInteger(config.max_seconds) || config.max_seconds < 1 || config.max_seconds > 30) throw new Error('config')
      if (abort.signal.aborted) return null
      const media = navigator.mediaDevices.getUserMedia({ audio: true })
      void media.then(value => { if (abort.signal.aborted) value.getTracks().forEach(track => track.stop()) }, () => {})
      stream = await untilAborted(media)
      if (abort.signal.aborted) return null
      await untilAborted(resumed)
      if (abort.signal.aborted) return null
      source = context.createMediaStreamSource(stream)
      processor = context.createScriptProcessor(4096, 1, 1)
      let count = 0
      let seconds = 0
      const max = Math.floor(context.sampleRate * config.max_seconds)
      processor.onaudioprocess = event => {
        const input = event.inputBuffer.getChannelData(0)
        const length = Math.min(input.length, max - count)
        if (length > 0) { blocks.push(input.slice(0, length)); count += length }
        const elapsed = Math.min(config.max_seconds, Math.floor(count / context!.sampleRate))
        if (elapsed !== seconds) { seconds = elapsed; progress(seconds, config.max_seconds) }
        if (count >= max) finish?.()
      }
      source.connect(processor); processor.connect(context.destination)
      status(`Recording. Tap Stop when finished.`)
      progress(0, config.max_seconds)
      await new Promise<void>(resolve => { finish = resolve; timer = setTimeout(resolve, config.max_seconds * 1000) })
      const rate = context.sampleRate
      cleanup()
      if (abort.signal.aborted) return null
      if (count < rate * 0.3) throw new Error('short')
      const samples = new Float32Array(count)
      let offset = 0
      for (const block of blocks) { samples.set(block, offset); offset += block.length }
      blocks.length = 0
      if (!samples.some(value => Math.abs(value) > 0.002)) throw new Error('silence')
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
      if (!result.ok) throw new Error(`http_${result.status}`)
      const data = await result.json()
      if (typeof data.text !== 'string') throw new Error()
      if (!data.text.trim()) throw new Error('silence')
      return data.text
    } catch (error) {
      const code = error instanceof Error ? error.message : ''
      const name = error instanceof Error ? error.name : ''
      const message = name === 'NotAllowedError' ? 'Microphone access was denied. Allow it in browser settings and try again.'
        : name === 'NotFoundError' ? 'No microphone found. Connect one and try again.'
        : name === 'NotReadableError' ? 'Microphone is busy or unavailable. Close other recording apps and try again.'
        : code === 'disabled' ? 'Voice input is not configured. You can still type your question.'
        : code === 'silence' ? 'No speech was detected. Check your microphone and try again.'
        : code === 'short' ? 'Recording was too short. Tap to talk and speak before stopping.'
        : code === 'http_429' ? 'Too many voice requests. Wait a minute and try again.'
        : code === 'http_503' ? 'Transcription is unavailable. Check server credentials and available credits.'
        : code === 'http_413' ? 'Recording exceeded the allowed limit. Please try a shorter question.'
        : code === 'http_400' ? 'The recording could not be read. Please record again.'
        : code === 'unsupported' ? 'Voice needs a supported browser on localhost or HTTPS.'
        : 'Could not transcribe this recording. Check your connection and try again.'
      if (!abort.signal.aborted) status(message)
      return null
    } finally {
      clearTimeout(deadline)
      if (timedOut) status('Voice input timed out. Please try again.')
      cleanup(); blocks.length = 0
      if (this.cancelCurrent === cancel) {
        this.cancelCurrent = null
        this.stopCurrent = null
      }
    }
  }

  stop(): void { this.stopCurrent?.() }
}
