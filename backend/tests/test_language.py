import json
import pytest
from fastapi.testclient import TestClient
from backend.app.domain.language import detect_language
from backend.app.main import create_app
from test_pinecone_chat import snapshot
from test_contract import assert_schema


@pytest.mark.parametrize('text,expected', [
    ('AU Aarambh account ke saath kaunsa debit card milta hai?', 'hinglish'),
    ('Kids savings account kaise kholen?', 'hinglish'),
    ('Mere debit card ki delivery kab hai?', 'hinglish'),
    ('What is a debit card?', 'en'),
    ('What is digital banking?', 'en'),
    ('\u092c\u091a\u0924 \u0916\u093e\u0924\u093e \u0915\u0948\u0938\u0947 \u0916\u094b\u0932\u0947\u0902?', 'hi'),
])
def test_language_detection(text, expected):
    assert detect_language(text) == expected


def test_ambiguous_text_keeps_user_preference():
    assert detect_language('AU Aarambh', 'hinglish') == 'hinglish'


@pytest.mark.parametrize('message,language', [
    ('AU Aarambh account ke saath kaunsa debit card milta hai?', 'hinglish'),
    ('\u092c\u091a\u0924 \u0916\u093e\u0924\u093e \u0915\u0948\u0938\u0947 \u0916\u094b\u0932\u0947\u0902?', 'hi'),
])
def test_automatic_refusal_language_and_no_unverified_claims(message, language):
    def forbidden(*args):
        pytest.fail('Unsupported non-English answer path must not issue a query')
    client = TestClient(create_app(snapshot(forbidden)))
    response = client.post('/v1/chat',json={'message':message,'locale':'en'})
    for frame in response.text.strip().split('\n\n'):
        event, data = frame.splitlines()
        record = {'event':event[7:],'data':json.loads(data[6:])}
        assert_schema(record,'chat-stream.schema.json')
        if record['event'] == 'answer':
            assert record['data']['language'] == language
            assert record['data']['path'] == 'CANNOT_FIND'
            assert record['data']['claims'] == []
            assert 'I could not' not in record['data']['notice']
