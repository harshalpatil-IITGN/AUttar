# Sarvam voice input proposal

Status: approved; implemented with offline checks. Live Sarvam and browser microphone verification pending.

## Approved contract

Add POST /v1/speech/transcriptions to contracts/openapi.yaml. Do not change
the existing chat request or its verify-before-reveal SSE response.

- Input: audio/wav request body, mono 16 kHz 16-bit PCM WAV; at most the configured limit (default 30 seconds)
  and seconds * 32000 + 4096 bytes. Optional output_mode query enum: transcribe, translit,
  codemix; default transcribe. Validate the actual WAV header and duration,
  rather than trusting the browser MIME type or declared duration.
- Success: JSON {text: string, sensitive: boolean}. Only the masked transcript
  crosses the backend boundary. No provider payload or raw transcript returned.
- Errors: fixed sanitized JSON codes for invalid_audio (400), too_large (413),
  rate_limited (429), speech_unavailable (503), and speech_failed (502).
- Apply per-client request limits and concurrency caps; no automatic paid retry.
- No audio, raw transcript, or provider error body in logs, cache, SQLite or S3.
  Bound and process requests in memory; configure infrastructure request logging
  accordingly. Provider retention must be checked separately before live use.

## Configuration prepared

SARVAM_API_KEY: secret from the Sarvam dashboard; backend only.
AUTTAR_SPEECH_PROVIDER: none until enabled; sarvam after implementation.
AUTTAR_SARVAM_MODEL: saaras:v4.
AUTTAR_VOICE_MAX_SECONDS: integer 1-30, default 30 (Sarvam REST ceiling).
The example template keeps all values blank. Restart the API after changing settings.

## Implementation after approval

1. Add the endpoint contract, synthetic fixtures and matching mock behavior.
2. Add an opt-in backend Sarvam REST adapter with a fixed HTTPS destination,
   bounded response, timeout and sanitized errors. Send WAV data directly from
   memory. Mask text immediately on receipt, before downstream processing.
3. Add push-to-talk capture in the widget. Record only after an explicit action;
   stop after the configured limit (default 30 seconds), on cancellation, close or disconnect. Release all
   microphone tracks. Encode mono WAV in memory and clear buffers afterward.
4. Show the masked transcript for editing. Require Ask before using existing
   chat. Explain that audio is sent to Sarvam; never request sensitive details.
   Support transcribe for original script and translit for Roman Hindi.
5. Test invalid/oversized audio, cancellation, missing key, quota failure,
   provider timeout and masking before logs/model calls. Check microphone
   permissions and keyboard operation on localhost and HTTPS deployment.
6. Run an opt-in live test with consented synthetic English, Hindi and Hinglish
   speech. Report product-name errors and transcription latency separately from
   answer quality. Hosted speech remains optional; text chat needs no AWS or key.

## Account setup

Sign up at https://indus.sarvam.ai and verify the account. Find API Keys in the
dashboard and create a project key. Paste it into the existing SARVAM_API_KEY
entry in the local .env; never paste it into chat. Review Billing and remaining
credits. Pay-as-you-go has no monthly fee; add prepaid credits when needed.

Official references (checked 16 December 2026):
- https://docs.sarvam.ai/api/getting-started/pricing
- https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/overview
