import { html, type SafeHtml } from '../html'
import { pageHeader, tile } from './layout'
import { count, timestamp } from '../format'

export interface CrawlReport {
  run_id: number
  run_status: string
  total: number
  statuses: Record<string, number>
  failures: { url: string; status: string; detail: string }[]
  short_text_pages: string[]
  pdfs: number
  chunks_written: number
  current_chunks_per_tier: Record<string, number>
}

export interface PipelineJob {
  id: string
  mode: 'crawl' | 'publish' | 'pipeline'
  status: string
  stage: string
  started_at: string
  finished_at: string | null
  completed: number
  total: number | null
  eta_seconds: number | null
  detail: string
  report: CrawlReport | null
  ocr: Record<string, number> | null
  snapshot_id: string | null
  limit: number | null
}

export interface PipelinePage {
  enabled: boolean
  publish_enabled: boolean
  publish_namespace: string | null
  ocr_available: boolean
  jobs: PipelineJob[]
  last_crawl: CrawlReport | null
}

function eta(value: number | null): string {
  if (value === null) return 'Estimating…'
  return `${Math.floor(value / 60)}m ${value % 60}s`
}

export function pipelineProgress(data: PipelinePage | null): SafeHtml {
  const job = data?.jobs[0]
  if (!job || job.status !== 'running') return html``
  return html`<div class="banner banner-warn" role="status"><strong>Crawl & ingest in progress</strong> · ${job.stage} · ${job.detail}
    ${job.total === null ? '' : ` · ${count(job.completed)}/${count(job.total)}`} · ETA ${eta(job.eta_seconds)}
    <a href="#/pipeline">View progress</a></div>`
}

export function pipelineView(data: PipelinePage, starting: boolean): SafeHtml {
  const job = data.jobs[0]
  const active = job?.status === 'running'
  const disabled = !data.enabled || active || starting
  const report = job?.report ?? data.last_crawl
  return html`${pageHeader('Crawl & Ingest Pipeline', 'Refresh approved public AU pages and documents, then publish the verified corpus to the active index. Jobs run on the server and continue while you navigate away.')}
    <article class="card"><h4>Start pipeline</h4>
      <form data-form="pipeline">
        <label>Action<select name="mode" ${disabled ? html`disabled` : ''}>
          <option value="crawl" selected>Discover and crawl only</option>
          <option value="pipeline" ${!data.publish_enabled ? html`disabled` : ''}>Discover, crawl, ingest and publish</option>
          <option value="publish" ${!data.publish_enabled ? html`disabled` : ''}>Publish existing crawl (retry or sync)</option>
        </select></label>
        <label>Optional URL limit (crawl only)<input name="limit" type="number" min="1" max="10000" placeholder="All eligible public URLs" ${disabled ? html`disabled` : ''}></label>
        <label><input type="checkbox" name="ocr" ${data.ocr_available ? html`checked` : html`disabled`}> Extract text from selected informational images using local OCR</label>
        ${!data.ocr_available ? html`<p class="muted">Local OCR language data is unavailable. Install it before enabling OCR. HTML and text PDFs can still be crawled.</p>` : ''}
        ${!data.publish_enabled ? html`<p class="muted">Publishing and automatic snapshot activation require the OpenAI/Pinecone runtime with its local corpus database.</p>` : ''}
        ${data.publish_namespace ? html`<p>Publication namespace <code>${data.publish_namespace}</code></p>` : ''}
        <label><input type="checkbox" name="confirm" required> I have approval to crawl the configured public AU origins and publish if selected.</label>
        <button type="submit" class="primary" ${disabled ? html`disabled` : ''}>${starting ? 'Starting…' : active ? 'Pipeline running' : 'Start pipeline'}</button>
        <p class="section-note">A full crawl uses robots.txt and at most one request per second. Publication uses configured Pinecone and S3 and may incur usage charges. The first publication into an isolated development namespace can upsert the entire corpus. A bounded crawl is for testing and cannot publish.</p>
      </form>
    </article>
    ${job ? html`<article class="card"><h4>Latest job</h4>
      <div class="tiles">${tile('Status', job.status.replaceAll('_', ' '))}${tile('Stage', job.stage)}
        ${tile('Progress', job.total === null ? count(job.completed) : `${count(job.completed)} / ${count(job.total)}`)}
        ${tile('Stage ETA', eta(job.eta_seconds))}</div>
      ${job.total !== null && job.total > 0 ? html`<progress value="${job.completed}" max="${job.total}" aria-label="Pipeline stage progress"></progress>` : active ? html`<progress aria-label="Pipeline stage in progress"></progress>` : ''}
      <p role="status">${job.detail}</p><p class="muted">Started ${timestamp(job.started_at)} ${job.finished_at ? ` · Finished ${timestamp(job.finished_at)}` : ''}</p>
      ${job.snapshot_id ? html`<p>Activated snapshot <code>${job.snapshot_id}</code></p>` : ''}
      ${job.ocr ? html`<h4>Image OCR</h4><dl class="facts">${Object.entries(job.ocr).map(([key, value]) => html`<dt>${key}</dt><dd>${count(value)}</dd>`)}</dl>` : ''}
    </article>` : html`<p class="muted">No pipeline jobs have been started.</p>`}
    ${report ? html`<article class="card"><h4>Crawl run #${report.run_id}</h4>
      <div class="tiles">${tile('URLs processed', count(report.total))}${tile('PDFs', count(report.pdfs))}${tile('Chunks written', count(report.chunks_written))}</div>
      <dl class="facts">${Object.entries(report.statuses).map(([key, value]) => html`<dt>${key.replaceAll('_', ' ')}</dt><dd>${count(value)}</dd>`)}</dl>
      <h4>Failures and blocked pages (${count(report.failures.length)})</h4><div class="table-wrap"><table><thead><tr><th>URL</th><th>Status</th><th>Detail</th></tr></thead>
      <tbody>${report.failures.slice(0, 100).map(row => html`<tr><td>${row.url}</td><td>${row.status}</td><td>${row.detail}</td></tr>`)}</tbody></table></div>
      ${report.short_text_pages.length ? html`<h4>Pages with insufficient extracted text</h4><ul>${report.short_text_pages.slice(0, 100).map(url => html`<li>${url}</li>`)}</ul>` : ''}
      <p class="muted">The first 100 entries are shown in each list. Full crawl details are available through the crawl report CLI.</p></article>` : ''}
    <article class="card"><h4>Recent jobs</h4><div class="table-wrap"><table><thead><tr><th>Action</th><th>Started</th><th>Status</th><th>Stage</th></tr></thead><tbody>
      ${data.jobs.map(row => html`<tr><td>${row.mode}</td><td>${timestamp(row.started_at)}</td><td>${row.status}</td><td>${row.stage}</td></tr>`)}</tbody></table></div></article>`
}
