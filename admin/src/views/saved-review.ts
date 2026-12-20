import { html, type SafeHtml } from '../html'
import { pageHeader, tile } from './layout'
import { count, percent, timestamp } from '../format'

export interface SavedHistory {
  available: boolean
  review_enabled: boolean
  summary: null | {
    total: number
    paths: Record<string, number>
    rated_turns: number
    partial_reviews: number
    correctness: number | null
    completeness: number | null
    citation_accuracy: number | null
    unsupported_claim_rate: number | null
  }
}

interface SavedTurn {
  id: string
  created_at: string
  question: string
  path: string
  language: string
  notice: string
  claims: { text: string; source_ids: string[] }[]
  sources: { id: string; title: string; url: string }[]
  claims_total: number
  citations_total: number
  rater_count: number
  my_score: { correctness: number; completeness: number; citations_correct: number; claims_unsupported: number } | null
}

export interface SavedReviewPage { items: SavedTurn[]; total: number; page: number; page_size: number }

export function savedHistorySummary(data: SavedHistory | null): SafeHtml {
  if (!data?.summary) return html``
  const s = data.summary
  return html`<article class="card"><h4>Retained chat history</h4>
    <div class="tiles">${tile('Saved questions', count(s.total), 'Includes conversations saved before dashboard telemetry began')}
      ${tile('Independently rated', count(s.rated_turns), `${count(s.partial_reviews)} awaiting another rater`)}</div>
    <p class="section-note">Saved turns and live request telemetry overlap. Historical latency and retrieval rankings cannot be reconstructed from the transcript. <a href="#/saved-review">Review saved chat quality</a>.</p>
  </article>`
}

function scoreSelect(name: string, label: string, value: number | undefined): SafeHtml {
  return html`<label>${label}<select name="${name}" required>
    <option value="" ${value === undefined ? html`selected` : ''}>Choose score</option>
    ${[0, 1, 2].map(score => html`<option value="${score}" ${value === score ? html`selected` : ''}>${score} — ${['Incorrect / missing', 'Partial', 'Correct / complete'][score]}</option>`)}</select></label>`
}

export function savedReviewView(data: SavedHistory, page: SavedReviewPage | null): SafeHtml {
  const s = data.summary
  return html`${pageHeader('Saved Chat Review', 'Quality of actual retained conversations, separate from the controlled benchmark. Two independent admin ratings are required for measured scores.')}
    ${s ? html`<div class="tiles">${tile('Saved questions', count(s.total))}${tile('Two-rater sample', count(s.rated_turns))}
      ${tile('Correctness', s.correctness === null ? 'Not evaluated' : percent(s.correctness))}
      ${tile('Completeness', s.completeness === null ? 'Not evaluated' : percent(s.completeness))}
      ${tile('Citation accuracy', s.citation_accuracy === null ? 'Not evaluated' : percent(s.citation_accuracy))}
      ${tile('Unsupported claims', s.unsupported_claim_rate === null ? 'Not evaluated' : percent(s.unsupported_claim_rate))}</div>
      <article class="card"><h4>Recorded answer paths</h4><dl class="facts">${Object.entries(s.paths).map(([path, n]) => html`<dt>${path}</dt><dd>${count(n)}</dd>`)}</dl>
      <p>These descriptive counts are from stored verified answer objects. Verification flags are not a human correctness score. Ratings do not reconstruct retrieval rank or latency.</p></article>` : html`<p>No history database is available.</p>`}
    ${!data.review_enabled ? html`<article class="card"><p>Individual conversation review is restricted to local development. Production displays aggregate counts and previously recorded ratings.</p></article>` : ''}
    ${page ? html`<article class="card"><h4>Reviewable saved questions (${page.total})</h4><p class="muted">Sensitive questions are excluded. Open a source to check the actual claim. Assign scores independently using the archived answer, with uncertainty counted as partial or unsupported.</p>
      ${page.items.map(turn => html`<details class="result"><summary>${turn.question} · ${turn.path} · ${turn.rater_count} rater(s) · ${timestamp(turn.created_at)}</summary>
        <p>${turn.notice}</p><ol>${turn.claims.map(claim => html`<li>${claim.text} ${claim.source_ids.map(id => html`<small>${turn.sources.find(s => s.id === id)?.title ?? 'Source unavailable'}</small>`)}</li>`)}</ol>
        <ul>${turn.sources.map(source => html`<li><a href="${source.url}" target="_blank" rel="noopener noreferrer">${source.title}</a></li>`)}</ul>
        <form data-form="saved-score" data-turn="${turn.id}">
          ${scoreSelect('correctness', 'Correctness', turn.my_score?.correctness)}${scoreSelect('completeness', 'Completeness', turn.my_score?.completeness)}
          <label>Correct citations (out of ${turn.citations_total})<input type="number" name="citations_correct" min="0" max="${turn.citations_total}" required value="${turn.my_score?.citations_correct ?? ''}"></label>
          <label>Unsupported claims (out of ${turn.claims_total})<input type="number" name="claims_unsupported" min="0" max="${turn.claims_total}" required value="${turn.my_score?.claims_unsupported ?? ''}"></label>
          <button class="primary" type="submit">Save my review</button>
        </form></details>`)}
      <div class="controls"><button data-action="saved-prev" ${page.page <= 1 ? html`disabled` : ''}>Previous</button>Page ${page.page} <button data-action="saved-next" ${page.page * page.page_size >= page.total ? html`disabled` : ''}>Next</button></div>
    </article>` : ''}`
}
