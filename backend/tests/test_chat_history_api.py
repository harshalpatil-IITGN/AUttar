import sqlite3

from fastapi.testclient import TestClient

from backend.app.main import create_app


def test_saved_chat_owner_masking_restore_and_delete(tmp_path, monkeypatch):
    db = tmp_path / 'history.db'

    class Snapshot:
        manifest = {'id': 'fixture', 'embedding': {'model': 'fixture', 'revision': '1'}}

    answer = {'fixture': False, 'verified': True, 'path': 'CANNOT_FIND',
              'language': 'en', 'claims': [], 'notice': 'No evidence.', 'confidence': 0}
    monkeypatch.setattr('backend.app.main.answer_masked_query', lambda *args, **kwargs: (answer, []))
    app = create_app(Snapshot(), history_database=db)
    owner, visitor = TestClient(app), TestClient(app)
    base = '/v1/history/sessions'
    assert owner.get(base).json() == {'sessions': []}
    assert owner.post(base, headers={'Sec-Fetch-Site': 'cross-site'}).status_code == 403
    created = owner.post(base)
    assert created.status_code == 201
    assert 'HttpOnly' in created.headers['set-cookie']
    assert 'SameSite=strict' in created.headers['set-cookie']
    session = created.json()['id']
    uri = f'{base}/{session}'
    question = {'session_id': session, 'message': 'My password is a private value'}
    assert visitor.post('/v1/chat', json=question).status_code == 404
    assert 'event: done' in owner.post('/v1/chat', json=question).text
    response = owner.get(uri)
    assert response.headers['cache-control'] == 'no-store'
    assert response.json()['turns'] == [{'question': '[Sensitive question omitted]',
                                         'answer': answer, 'sources': [], 'followups': []}]
    assert owner.get(base).json()['sessions'][0]['id'] == session
    assert visitor.get(uri).status_code == 404
    assert visitor.delete(uri).status_code == 404
    assert owner.delete(uri).status_code == 204
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT COUNT(*) FROM interactions').fetchone() == (0,)
