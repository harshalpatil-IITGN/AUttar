"""Retrieve candidate IDs from Pinecone; cite only the pinned local corpus."""
from math import isfinite
import re
import sqlite3

from backend.app.domain.retrieval import Passage, RankedPassage, RetrievalResult
from backend.app.domain.live_snapshot import DATABASE
from backend.app.index_contract import chunk_prefix
from backend.app.guardrails.mask import mask_question
from backend.app.ingestion.scope import AU_IMAGE_HOST, URLPolicy
from urllib.parse import urlsplit


class PineconeSnapshot:
    def __init__(self, payload, host, key, *, request, min_score=0.65):
        self.manifest = payload['manifest']
        self.chunks = {chunk['id']: chunk for chunk in payload['chunks']}
        self.index = self
        self.host, self._key, self.request = host, key, request
        self.min_score = min_score
        self.database = None
        policy = URLPolicy.from_env()
        if len(self.chunks) != len(payload['chunks']):
            raise ValueError('Duplicate chunk IDs in Pinecone snapshot')
        for chunk in self.chunks.values():
            if (policy.clean(chunk['url']) != chunk['url']
                    or urlsplit(chunk['url']).hostname == AU_IMAGE_HOST
                    or not re.fullmatch(re.escape(chunk_prefix(chunk['url'])) + r'[1-9][0-9]*', chunk['id'])):
                raise ValueError('Invalid canonical chunk in Pinecone snapshot')

    @classmethod
    def load(cls):
        from scripts.publish_snapshot import banking_namespace, load_e5_snapshot, pinecone_settings, pinecone_request
        _, payload = load_e5_snapshot()
        manifest = payload['manifest']
        if not banking_namespace(manifest.get('namespace')):
            raise ValueError('Publish the banking corpus before starting Pinecone chat')
        host, key = pinecone_settings()
        with sqlite3.connect(DATABASE.resolve().as_uri() + '?mode=ro', uri=True) as connection:
            row = connection.execute(
                'SELECT record_count FROM snapshot_publications WHERE snapshot_id=? AND index_host=?',
                (manifest['id'], host),
            ).fetchone()
        if not row or row[0] != len(payload['chunks']):
            raise ValueError('The local banking snapshot has no matching completed publication')
        instance = cls(payload, host, key, request=pinecone_request)
        instance.database = DATABASE
        return instance

    def ensure_current(self):
        if self.database is None:
            return
        with sqlite3.connect(self.database.resolve().as_uri() + '?mode=ro', uri=True) as db:
            tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'corpus_publication_pending' in tables and db.execute('SELECT 1 FROM corpus_publication_pending').fetchone():
                raise RuntimeError('Corpus publication is incomplete; finish or retry publication')
            if 'corpus_active_snapshot' in tables:
                row = db.execute('SELECT snapshot_id FROM corpus_active_snapshot WHERE id=1').fetchone()
                if row and row[0] != self.manifest['id']:
                    raise RuntimeError('Corpus was refreshed; reload the active snapshot')

    def search(self, masked_query, *, limit=20):
        self.ensure_current()
        question = mask_question(masked_query)
        if question.sensitive:
            return RetrievalResult(self.manifest['id'], ())
        namespace = self.manifest.get('namespace', 'banking')
        result = self.request(self.host, self._key, 'POST', f'/namespaces/{namespace}/documents/search', {
            'top_k': min(limit, 32),
            'score_by': [{'type': 'embed', 'fields': ['chunk_text'], 'query': question.text}],
        })
        self.ensure_current()
        hits, seen = [], set()
        for match in result['matches']:
            id_ = match['_id']
            chunk = self.chunks.get(id_)
            score = float(match['_score'])
            if chunk is None or id_ in seen or not isfinite(score) or score < self.min_score:
                continue
            # Never use remotely returned text as answer content or instructions.
            seen.add(id_)
            hits.append(RankedPassage(Passage(id_, chunk['text'], chunk['product'], chunk['tier']), score))
        return RetrievalResult(self.manifest['id'], tuple(hits))
