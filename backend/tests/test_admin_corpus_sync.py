"""Regression cases for the integrated admin, OCR and numeric answer paths."""

from pathlib import Path
from threading import Event
import json

import pytest
from fastapi.testclient import TestClient

from admin_support import QUESTION, WRITE, add_admin, admin_app, login
from backend.app.admin.pipeline import Pipeline
from backend.app.domain.grounded_chat import Draft, SearchPlan, Review, compose_answer
from backend.app.ingestion.extract import extract_html
from backend.app.ingestion.image_ocr import ImageOCR, agreed_lines, is_image_url
from backend.app.ingestion.scope import Scope, URLPolicy, UnsafeURL
from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from backend.app.ingestion.runner import crawl, refresh_targets
from backend.app.ingestion.fetcher import Fetcher, Response
from backend.app.index_contract import chunk_prefix
from test_openai_grounded_chat import FixtureModel, procedure_chunk, ask


def test_numeric_claim_must_be_verbatim_and_bound_to_cited_passage():
    url = 'https://www.au.bank.in/personal-banking/credit-cards'
    quote = 'Primary cardholder Self Employed: 25 years to 65 years'
    chunk = procedure_chunk('/personal-banking/credit-cards', 'AU Credit Cards', quote)
    model = FixtureModel()
    model.responses[Draft] = Draft(path='ANSWER', claims=[{'text': quote, 'source_id': 1, 'quote': quote}], followups=[])
    from backend.app.guardrails.mask import mask_question
    answer, sources, _ = compose_answer(mask_question('What is AU credit card eligibility?'), 'en', {1: chunk}, model)
    assert answer['path'] == 'ANSWER' and answer['claims'][0]['text'] == quote
    assert sources[0]['url'] == url
    model.responses[Draft].claims[0].text = 'Primary cardholder Self Employed: 21 years to 65 years'
    answer, _, _ = compose_answer(mask_question('What is AU credit card eligibility?'), 'en', {1: chunk}, model)
    assert answer['path'] == 'CANNOT_FIND'
    model.responses[Draft].claims[0].text = quote
    chunk['text'] = 'Image text (OCR)\n' + quote
    assert compose_answer(mask_question('What is AU credit card eligibility?'), 'en', {1: chunk}, model)[0]['path'] == 'CANNOT_FIND'


def test_missing_product_clarifies_without_guessing():
    model = FixtureModel()
    frames = ask(model, 'What are the steps for it?')
    assert frames[2]['data']['claims'] == []
    assert 'Which AU product' in frames[2]['data']['notice']
    assert model.calls == []


def test_ocr_uses_safe_aem_asset_and_selects_safety_poster():
    page = 'https://www.au.bank.in/'
    poster = 'https://aemassets.au.bank.in/is/image/aubank/RBI-FLW_400x250_1-re?fmt=webp'
    body = f'''<main><h2>Stay informed, stay safe</h2><img alt="Alert banner" src="{poster}">
        <img alt="Ambassador holding a card" src="https://aemassets.au.bank.in/is/image/aubank/photo?fmt=webp">
        <img alt="logo" src="https://www.au.bank.in/logo.png"></main>'''.encode()
    document = extract_html(body, page)
    assert [i.url for i in document.images] == [poster]
    policy = URLPolicy.from_env()
    with pytest.raises(UnsafeURL):
        policy.clean(poster + '&redirect=https://other.invalid')
    scope = Scope.load(Path('config/crawl_scope.yaml'), all_banking=True)
    assert scope.classify(poster).out_of_scope
    assert not scope.classify('https://offers.au.bank.in/').out_of_scope
    assert scope.classify('https://offers.au.bank.in/claim').out_of_scope
    calls = []
    def transport(url, headers, timeout):
        calls.append(url)
        if url.endswith('/robots.txt'):
            return Response(200, {}, b'User-agent: *\nDisallow:')
        return Response(200, {'content-type': 'image/png'}, b'fixture image')
    f = Fetcher(policy, 'fixture@example.invalid', transport=transport, now=lambda: 0, sleep=lambda _: None)
    text = 'A money mule is a person who transfers illegally acquired money on behalf of someone else.'
    ocr = ImageOCR(f, recognize=lambda _: text)
    augmented = ocr.augment(document)
    assert augmented.blocks[-1].text == text
    assert 'Image text (OCR)' in augmented.blocks[-1].heading
    assert ocr.stats['accepted'] == 1 and calls[-1].endswith('fmt=png')
    assert agreed_lines('Amoney mule is a\nperson who transfers or\nmoves illegally acquired\nmoney on behalf of\nsomeone else.',
                        'A money mule isa\nperson who transfers or\nmoves illegally acquired\nmoney on behalf of\nsomeone else.') == (
                            'A money mule is a person who transfers or moves illegally acquired money on behalf of someone else.')


def test_refresh_rechecks_removed_sitemap_page(tmp_path):
    policy = URLPolicy.from_env()
    scope = Scope.load(Path('config/crawl_scope.yaml'), all_banking=True)
    old = 'https://www.au.bank.in/personal-banking/retired'
    inventory = tmp_path / 'sitemap.csv'
    inventory.write_text('url,page_type\nhttps://www.au.bank.in/personal-banking/new,product\n', encoding='utf-8')
    with CrawlStore(tmp_path / 'test.db') as store:
        store.save(old, old, {}, 'old public information', [{'id': chunk_prefix(old)+'1', 'url': old, 'tier': 3, 'content_hash': '0'*64}])
        targets = refresh_targets(store, inventory, policy, scope)
        assert (old, False) in targets
        def transport(url, *_):
            if url.endswith('/robots.txt'):
                return Response(200, {}, b'User-agent: *\nDisallow:')
            return Response(404, {}, b'gone')
        f = Fetcher(policy, 'fixture@example.invalid', transport=transport, now=lambda: 0, sleep=lambda _: None)
        run = crawl(store, f, scope, [(old, False)])
        assert store.report(run)['statuses'] == {'tombstoned': 1}
        assert not store.chunks()


def test_blocked_optional_origin_does_not_retry_or_stop_main_crawl(tmp_path):
    policy = URLPolicy.from_env()
    scope = Scope.load(Path('config/crawl_scope.yaml'), all_banking=True)
    scope.short_words = 3
    offers = 'https://offers.au.bank.in/'
    main = 'https://www.au.bank.in/personal-banking/credit-cards'
    calls = []
    def transport(url, *_):
        calls.append(url)
        if url.startswith(offers):
            return Response(403, {}, b'Blocked')
        if url.endswith('/robots.txt'):
            return Response(200, {}, b'User-agent: *\nDisallow:')
        return Response(200, {}, b'<main><h1>Fixture card</h1><p>Public card criteria and guidance.</p></main>')
    f = Fetcher(policy, 'fixture@example.invalid', transport=transport, now=lambda: 0, sleep=lambda _: None)
    with CrawlStore(tmp_path/'test.db') as store:
        run = crawl(store, f, scope, [(offers, False), (main, False)])
        assert store.report(run)['statuses'] == {'blocked_by_site': 1, 'ok': 1}
        assert store.report(run)['run_status'] == 'completed'
        assert len([url for url in calls if url.startswith(offers)]) == 1


def test_development_vector_upsert_isolated_from_legacy_namespace(tmp_path, monkeypatch):
    from scripts import publish_snapshot as publish
    indexes = {'banking': {'old': {'_id': 'old'}}, 'banking-development': {}}
    calls = []
    def request(host, key, method, path, body=None):
        namespace = path.split('/')[2]
        calls.append(namespace)
        if method == 'GET':
            return {'record_count': len(indexes[namespace])}
        indexes[namespace].update((record['_id'], record) for record in body['documents'])
    monkeypatch.setattr(publish, 'pinecone_request', request)
    with CrawlStore(tmp_path/'test.db') as store:
        store.db.execute('INSERT INTO pinecone_documents VALUES (?,?,?)', ('fixture','old','legacy'))
        store.db.commit()
        payload = {'manifest': {'namespace': 'banking-development'}, 'chunks': [
            {'id': 'updated', 'text': 'Fixture content', 'url': 'https://www.au.bank.in/'}]}
        publish.sync_banking_index(store, payload, 'fixture', 'fake')
        assert set(calls) == {'banking-development'}
        assert set(indexes['banking']) == {'old'} and set(indexes['banking-development']) == {'updated'}


def test_pipeline_status_persists_while_client_changes_page(tmp_path, monkeypatch):
    entered, finish = Event(), Event()
    def execute(self, job, ocr):
        job.update(stage='upsert', completed=40, total=80, eta_seconds=3, detail='Upsert batch 1/2')
        self.save(job)
        entered.set()
        finish.wait(5)
        job.update(status='completed', stage='finished', completed=80, eta_seconds=0)
        self.save(job)
    monkeypatch.setattr(Pipeline, 'execute', execute)
    app = admin_app(tmp_path, corpus_database=tmp_path/'fixture.db')
    client = TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 1234))
    assert client.get('/v1/admin/dashboard/pipeline').status_code == 401
    add_admin(app)
    assert login(client).status_code == 204
    body = {'mode':'crawl','confirm':True,'ocr':False,'limit':2}
    assert client.post('/v1/admin/dashboard/pipeline', json=body).status_code == 403
    assert client.post('/v1/admin/dashboard/pipeline', json=body, headers=WRITE).status_code == 202
    assert entered.wait(5)
    try:
        assert client.get('/v1/admin/dashboard/overview').status_code == 200
        job = client.get('/v1/admin/dashboard/pipeline').json()['jobs'][0]
        assert job['completed'] == 40 and job['eta_seconds'] == 3
        assert client.post('/v1/admin/dashboard/pipeline', json=body, headers=WRITE).status_code == 409
    finally:
        finish.set()


def test_saved_history_counts_and_two_reviewers(tmp_path):
    app = admin_app(tmp_path, history_database=tmp_path/'history.db')
    a = TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1',1234))
    b = TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1',1235))
    session = a.post('/v1/history/sessions').json()['id']
    a.post('/v1/chat', json={'message':QUESTION,'session_id':session})
    for user, client in [('admin',a), ('reviewer',b)]:
        add_admin(app, user)
        assert login(client,user).status_code == 204
    summary = a.get('/v1/admin/dashboard/saved-history').json()['summary']
    assert summary['total'] == 1 and summary['correctness'] is None
    turn = a.get('/v1/admin/dashboard/saved-review').json()['items'][0]
    body = {'correctness':2, 'completeness':1, 'citations_correct':turn['citations_total'], 'claims_unsupported':0}
    for client in (a,b):
        assert client.put('/v1/admin/dashboard/saved-review/'+turn['id'],json=body,headers=WRITE).status_code == 200
    summary = a.get('/v1/admin/dashboard/saved-history').json()['summary']
    assert summary['rated_turns'] == 1 and summary['correctness'] == 100 and summary['completeness'] == 50
    assert a.delete('/v1/history/sessions/'+session).status_code == 204
    assert a.get('/v1/admin/dashboard/saved-history').json()['summary']['total'] == 0
