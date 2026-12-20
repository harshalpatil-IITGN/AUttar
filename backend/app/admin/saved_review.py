"""Review retained, masked chats without fabricating historical telemetry.

Question/answer review is available only on a local development origin. The
production dashboard can read aggregate counts without reading question text.
Ratings are tied to retained interactions and expire/delete alongside them.
"""

from collections import Counter, defaultdict
import json
from pathlib import Path
from urllib.parse import urlsplit

from backend.app.adapters.storage.sqlite_util import connect, iso
from backend.app.guardrails.mask import mask_question
from backend.app.ingestion.scope import PUBLIC_AU_HOSTS


class SavedReview:
    def __init__(self, database):
        self.database = Path(database) if database is not None else None
        if self.available:
            with connect(self.database) as db:
                db.execute('''CREATE TABLE IF NOT EXISTS saved_chat_reviews (
                    interaction_id TEXT NOT NULL REFERENCES interactions(id) ON DELETE CASCADE,
                    rater TEXT NOT NULL, correctness INTEGER NOT NULL, completeness INTEGER NOT NULL,
                    citations_correct INTEGER NOT NULL, claims_unsupported INTEGER NOT NULL,
                    citations_total INTEGER NOT NULL, claims_total INTEGER NOT NULL,
                    PRIMARY KEY(interaction_id, rater))''')

    @property
    def available(self):
        return self.database is not None and self.database.is_file()

    @staticmethod
    def reviewable(row):
        question = mask_question(row['masked_question'])
        return not question.sensitive and question.text != '[Sensitive question omitted]'

    @staticmethod
    def content(row):
        answer = json.loads(row['verified_answer_json'])
        claims = list(answer.get('claims') or []) + list(answer.get('options') or [])
        if answer.get('handoff_channel'):
            claims.append(answer['handoff_channel'])
        sources = []
        for source in json.loads(row['sources_json']):
            url = urlsplit(source.get('url', ''))
            if url.scheme == 'https' and url.netloc in PUBLIC_AU_HOSTS:
                sources.append({'id': source['id'], 'title': mask_question(source['title']).text,
                                'url': source['url']})
        return {'question': mask_question(row['masked_question']).text,
                'path': answer.get('path', 'unknown'), 'language': answer.get('language', 'unknown'),
                'notice': mask_question(answer.get('notice') or '').text,
                'claims': [{'text': mask_question(claim['text']).text, 'source_ids': claim['source_ids']} for claim in claims],
                'sources': sources, 'claims_total': len(claims),
                'citations_total': sum(len(c['source_ids']) for c in claims)}

    def aggregates(self, since=None):
        if not self.available:
            return None
        where = 'expires_at > ?' + (' AND created_at >= ?' if since else '')
        args = (iso(), since) if since else (iso(),)
        with connect(self.database, readonly=True) as db:
            paths = dict(db.execute(f'''SELECT json_extract(verified_answer_json,'$.path'), COUNT(*)
                                        FROM interactions WHERE {where} GROUP BY 1''', args).fetchall())
            ratings = db.execute(f'''SELECT r.* FROM saved_chat_reviews r JOIN interactions i
                                      ON r.interaction_id=i.id WHERE {where}''', args).fetchall()
        by_turn = defaultdict(list)
        for rating in ratings:
            by_turn[rating['interaction_id']].append(rating)
        rated = [group for group in by_turn.values() if len(group) >= 2]
        def ratio(numerator, denominator):
            return round(100 * numerator / denominator, 1) if denominator else None
        def average(group, field):
            return sum(r[field] for r in group) / len(group)
        return {'total': sum(paths.values()), 'paths': paths, 'rated_turns': len(rated),
                'partial_reviews': len(by_turn) - len(rated),
                'correctness': ratio(sum(average(g, 'correctness') for g in rated), 2 * len(rated)),
                'completeness': ratio(sum(average(g, 'completeness') for g in rated), 2 * len(rated)),
                'citation_accuracy': ratio(sum(average(g, 'citations_correct') for g in rated),
                                           sum(average(g, 'citations_total') for g in rated)),
                'unsupported_claim_rate': ratio(sum(average(g, 'claims_unsupported') for g in rated),
                                                sum(average(g, 'claims_total') for g in rated))}

    def page(self, rater, page, size):
        items = []
        with connect(self.database, readonly=True) as db:
            rows = db.execute('''SELECT id, created_at, masked_question, verified_answer_json, sources_json
                FROM interactions WHERE expires_at > ? ORDER BY created_at DESC, id DESC''', (iso(),))
            total = 0
            for row in rows:
                if not self.reviewable(row):
                    continue
                total += 1
                if (page - 1) * size < total <= page * size:
                    rating = db.execute('SELECT * FROM saved_chat_reviews WHERE interaction_id=? AND rater=?',
                                        (row['id'], rater)).fetchone()
                    raters = db.execute('SELECT COUNT(*) FROM saved_chat_reviews WHERE interaction_id=?', (row['id'],)).fetchone()[0]
                    items.append({'id': row['id'], 'created_at': row['created_at'], **self.content(row),
                                  'rater_count': raters, 'my_score': dict(rating) if rating else None})
        return {'items': items, 'total': total, 'page': page, 'page_size': size}

    def rate(self, interaction_id, rater, values):
        with connect(self.database) as db:
            row = db.execute('SELECT * FROM interactions WHERE id=? AND expires_at > ?', (interaction_id, iso())).fetchone()
            if row is None or not self.reviewable(row):
                return False
            content = self.content(row)
            if values['citations_correct'] > content['citations_total'] or values['claims_unsupported'] > content['claims_total']:
                raise ValueError('review_counts_exceed_totals')
            db.execute('INSERT OR REPLACE INTO saved_chat_reviews VALUES (?,?,?,?,?,?,?,?)',
                       (interaction_id, rater, values['correctness'], values['completeness'],
                        values['citations_correct'], values['claims_unsupported'],
                        content['citations_total'], content['claims_total']))
        return True
