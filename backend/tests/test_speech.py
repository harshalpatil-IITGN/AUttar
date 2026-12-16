import io
import wave
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.speech import install_speech


def audio(seconds=1):
    out = io.BytesIO()
    with wave.open(out, 'wb') as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(16000)
        f.writeframes(b'\0\0' * (16000 * seconds))
    return out.getvalue()


def client(settings=None, provider=None, fixture=False):
    app = FastAPI()
    install_speech(app, settings=settings or {'AUTTAR_SPEECH_PROVIDER': 'sarvam', 'SARVAM_API_KEY': 'synthetic'}, transcribe=provider, fixture=fixture)
    return TestClient(app)


def test_mask_before_return_and_accept_exact_limit():
    seen = []
    def provider(data, mode):
        seen.append(mode)
        return 'my PIN is 123456'
    c = client({'AUTTAR_SPEECH_PROVIDER': 'sarvam', 'SARVAM_API_KEY': 'synthetic', 'AUTTAR_VOICE_MAX_SECONDS': '2'}, provider)
    result = c.post('/v1/speech/transcriptions?output_mode=translit', content=audio(2), headers={'Content-Type': 'audio/wav'})
    assert result.status_code == 200
    assert '123456' not in result.text
    assert result.json()['sensitive'] is True
    assert seen == ['translit']
    assert c.post('/v1/speech/transcriptions', content=audio(3)).status_code == 413


def test_bad_audio_and_provider_errors_are_sanitized():
    def fail(*args):
        raise ValueError('secret raw transcript')
    c = client(provider=fail)
    assert c.post('/v1/speech/transcriptions', content=b'bad', headers={'Content-Type': 'audio/wav'}).status_code == 400
    result = c.post('/v1/speech/transcriptions', content=audio(), headers={'Content-Type': 'audio/wav'})
    assert result.json() == {'code': 'speech_failed'}
    assert result.status_code == 502


def test_disabled_fixture_and_rate_limit():
    assert client({'AUTTAR_SPEECH_PROVIDER': 'none'}).get('/v1/speech/config').json()['enabled'] is False
    c = client(fixture=True)
    for _ in range(10):
        r = c.post('/v1/speech/transcriptions', content=audio(), headers={'Content-Type': 'audio/wav'})
        assert r.status_code == 200
        assert 'Synthetic' in r.json()['text']
    assert c.post('/v1/speech/transcriptions').status_code == 429


@pytest.mark.parametrize('limit', ['0', '31', 'bad'])
def test_invalid_configuration(limit):
    with pytest.raises(ValueError):
        client({'AUTTAR_VOICE_MAX_SECONDS': limit})
