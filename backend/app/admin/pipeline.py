"""Server-owned crawl and publication jobs, independent of browser polling."""

from contextlib import contextmanager
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
from threading import Condition, Lock, Thread
from time import monotonic
from uuid import uuid4

from backend.app.adapters.storage.sqlite_util import connect, iso
from backend.app.adapters.storage.sqlite_crawl import CrawlStore
from backend.app.domain.live_snapshot import ROOT
from backend.app.ingestion.cli import crawl_contact
from backend.app.ingestion.fetcher import Fetcher
from backend.app.ingestion.image_ocr import ImageOCR, ocr_available
from backend.app.ingestion.runner import crawl, refresh_targets
from backend.app.ingestion.scope import Scope, URLPolicy
from backend.app.ingestion.sitemap import discover
from backend.app.ingestion.job_lock import corpus_job_lock


class PipelineBusy(RuntimeError):
    pass


def publication_namespace():
    environment = (os.environ.get('AUTTAR_ENVIRONMENT') or 'development').lower()
    return os.environ.get('AUTTAR_PUBLISH_NAMESPACE') or (
        'banking' if environment == 'production' else 'banking-staging' if environment == 'staging' else 'banking-development')


def seed_existing_snapshot(store):
    """The deployed demo DB may contain publication metadata only.

    Restore the public pinned chunks and ownership records before incremental
    refresh, without copying any guest or admin data from another machine.
    """
    from backend.app.domain.live_snapshot import DATABASE
    from scripts.publish_snapshot import load_e5_snapshot, pinecone_records, BANKING_NAMESPACE
    if store.path != DATABASE or store.db.execute('SELECT 1 FROM chunks LIMIT 1').fetchone():
        return
    _, payload = load_e5_snapshot()
    manifest = payload['manifest']
    publications = store.db.execute('SELECT index_host FROM snapshot_publications WHERE snapshot_id=? AND record_count=?',
                                    (manifest['id'], len(payload['chunks']))).fetchall()
    if not publications:
        raise ValueError('Cannot seed an unverified corpus snapshot')
    pages = defaultdict(list)
    for chunk in payload['chunks']:
        pages[chunk['url']].append(chunk)
    namespace = manifest['namespace']
    records = pinecone_records(payload)
    with store.db:
        for url, chunks in pages.items():
            store.db.execute('INSERT INTO crawl_pages VALUES (?,?,?)', (url, chunks[0]['content_hash'], '\n'.join(c['text'] for c in chunks)))
            store.db.execute('INSERT INTO crawl_resources VALUES (?,?,NULL,NULL)', (url, url))
        store.db.executemany('INSERT INTO chunks VALUES (?,?,?,?)',
                             [(c['id'], c['url'], c['tier'], json.dumps(c)) for c in payload['chunks']])
        for publication in publications:
            host = publication['index_host']
            owner = host if namespace == BANKING_NAMESPACE else f'{host}/{namespace}'
            store.db.executemany('INSERT OR IGNORE INTO pinecone_documents VALUES (?,?,?)',
                [(owner, record['_id'], sha256(json.dumps(record, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest())
                 for record in records])


class SnapshotGate:
    """Drain in-progress answers before synchronizing the mutable namespace."""
    def __init__(self):
        self.condition = Condition()
        self.readers = 0
        self.publishing = False

    @contextmanager
    def read(self):
        with self.condition:
            if self.publishing:
                raise PipelineBusy('publication_in_progress')
            self.readers += 1
        try:
            yield
        finally:
            with self.condition:
                self.readers -= 1
                self.condition.notify_all()

    @contextmanager
    def publish(self):
        with self.condition:
            if self.publishing:
                raise PipelineBusy('publication_in_progress')
            self.publishing = True
            self.condition.wait_for(lambda: self.readers == 0)
        try:
            yield
        finally:
            with self.condition:
                self.publishing = False
                self.condition.notify_all()


class Pipeline:
    def __init__(self, data_dir, database, *, publication=None):
        self.database = Path(database) if database is not None else None
        self.file = Path(data_dir) / 'pipeline.db'
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self.publication = publication
        self.lock = Lock()
        self.thread = None
        with connect(self.file) as db:
            db.execute('CREATE TABLE IF NOT EXISTS pipeline_jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL)')
            for row in db.execute('SELECT id, state FROM pipeline_jobs').fetchall():
                job = json.loads(row['state'])
                if job['status'] == 'running':
                    job.update(status='interrupted', finished_at=iso(), detail='Server restarted; start a new job to resume.')
                    self._save(db, job)

    @staticmethod
    def _save(db, job):
        db.execute('INSERT OR REPLACE INTO pipeline_jobs VALUES (?,?)', (job['id'], json.dumps(job)))

    def save(self, job):
        with connect(self.file) as db:
            self._save(db, job)

    def status(self):
        with connect(self.file, readonly=True) as db:
            jobs = [json.loads(row['state']) for row in db.execute('SELECT state FROM pipeline_jobs ORDER BY rowid DESC LIMIT 12')]
        last_crawl = None
        if self.database is not None and self.database.is_file():
            with connect(self.database, readonly=True) as db:
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='crawl_runs'").fetchone():
                    store = CrawlStore(self.database)
                    store.db = db
                    last_crawl = store.report()
        return {'enabled': self.database is not None, 'publish_enabled': self.publication is not None,
                'publish_namespace': publication_namespace() if self.publication is not None else None,
                'ocr_available': ocr_available(), 'jobs': jobs, 'last_crawl': last_crawl}

    def running(self):
        return self.thread is not None and self.thread.is_alive()

    def start(self, *, mode, ocr, limit):
        if self.database is None or (mode != 'crawl' and self.publication is None):
            raise ValueError('pipeline_unavailable')
        if mode != 'publish' and ocr and not ocr_available():
            raise ValueError('ocr_unavailable')
        with self.lock:
            if self.running():
                raise PipelineBusy('pipeline_running')
            job = {'id': uuid4().hex, 'mode': mode, 'status': 'running', 'stage': 'starting',
                   'started_at': iso(), 'finished_at': None, 'completed': 0, 'total': None,
                   'eta_seconds': None, 'detail': 'Starting pipeline', 'report': None,
                   'ocr': None, 'snapshot_id': None, 'limit': limit}
            self.save(job)
            self.thread = Thread(target=self.execute, args=(job, ocr), name='auttar-corpus-pipeline', daemon=True)
            self.thread.start()
        return job.copy()

    def execute(self, job, use_ocr):
        def progress(stage, completed, total, eta, detail):
            job.update(stage=stage, completed=completed, total=total, eta_seconds=eta, detail=detail)
            self.save(job)

        from contextlib import ExitStack
        stack = ExitStack()
        try:
            stack.enter_context(corpus_job_lock(self.database.parent))
            policy = URLPolicy.from_env()
            scope = Scope.load(ROOT / 'config/crawl_scope.yaml', all_banking=True)
            if job['mode'] != 'publish':
                progress('discover', 0, None, None, 'Discovering approved public sitemaps and entry pages')
                fetcher = Fetcher(policy, crawl_contact())
                inventory = self.database.parent / 'inventory/sitemap_urls.csv'
                discover(fetcher, scope, inventory)
                ocr = ImageOCR(fetcher) if use_ocr else None
                with CrawlStore(self.database) as store:
                    seed_existing_snapshot(store)
                    targets = refresh_targets(store, inventory, policy, scope, limit=job['limit'])
                    if not targets:
                        raise ValueError('empty_inventory')
                    started = monotonic()
                    progress('crawl', 0, len(targets), None, 'Fetching public HTML, PDFs and selected images')

                    def crawl_progress(done, waiting):
                        remaining = round((monotonic() - started) * waiting / done) if done else None
                        if ocr:
                            job['ocr'] = dict(ocr.stats)
                        progress('crawl', done, done + waiting, remaining, 'Fetching and ingesting approved URLs')

                    run_id = crawl(store, fetcher, scope, targets, follow_links=True, limit=job['limit'],
                                   progress=crawl_progress, image_ocr=ocr)
                    job['report'] = store.report(run_id)
                    if ocr:
                        job['ocr'] = dict(ocr.stats)
                    if job['report']['run_status'] != 'completed':
                        raise RuntimeError('crawl_incomplete')
                self.save(job)
            if job['mode'] != 'crawl':
                progress('archive', 0, None, None, 'Preparing publication; waiting for active answers to finish')
                job['snapshot_id'] = self.publication(self.database, policy, scope, progress)
            report = job.get('report') or {}
            counts = report.get('statuses', {})
            warnings = any(counts.get(key) for key in ('failed', 'blocked_by_robots', 'blocked_by_site', 'short_text')) or bool((job.get('ocr') or {}).get('failed'))
            if job['total'] is not None:
                job['completed'] = job['total']
            job.update(status='completed_with_warnings' if warnings else 'completed', stage='finished', eta_seconds=0,
                       detail='Completed; review skipped or failed URLs.' if warnings else 'Completed successfully.')
        except Exception:
            # Do not persist exceptions from providers or arbitrary fetched content.
            job.update(status='failed', eta_seconds=None,
                       detail=f"Pipeline stopped during {job['stage']}. Check approved crawl access, OCR or publication configuration and retry.")
        finally:
            stack.close()
            job['finished_at'] = iso()
            self.save(job)
