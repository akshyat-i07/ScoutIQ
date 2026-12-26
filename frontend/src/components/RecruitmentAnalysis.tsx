import { useLayoutEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'
import type { RecruitmentRecommendation } from '../api'
import { ageLabel, number, profileLink, role } from '../format'
import { ComparisonRadar } from './ComparisonRadar'
import { SaveButton } from './Ui'
import { EligibleEstimate } from './Valuation'

const exposureGroups = {
  Shooting: ['Shots attempted', 'Non-penalty goals', 'Non-penalty xG'],
  'Aerial duels': ['Total aerial duels', 'Aerial duels won', 'Aerial duels lost'],
  Dribbling: ['Take-ons attempted', 'Successful take-ons'],
  Passing: ['Passes attempted', 'Completed passes'],
  Goalkeeping: ['Shots on target faced', 'Long passes attempted', 'Long passes completed', 'Cross opportunities', 'Crosses stopped'],
}

export function RecruitmentAnalysis({ item, labels, canCompare, onCompare, close }: {
  item: RecruitmentRecommendation
  labels: Record<string, string>
  canCompare: boolean
  onCompare: () => void
  close: () => void
}) {
  const { pathname } = useLocation()
  const dialog = useRef<HTMLDialogElement>(null)
  useLayoutEffect(() => {
    const panel = dialog.current
    const body = document.body
    const overflow = body.style.overflow
    body.style.overflow = 'hidden'
    panel?.showModal()
    return () => { panel?.close(); body.style.overflow = overflow }
  }, [])
  const row = item.profile
  const analysis = item.analysis
  const usable = (analysis?.metrics ?? []).flatMap(metric => {
    const percentile = metric.values[0].percentile
    return percentile === null ? [] : [{ name: metric.name, percentile }]
  }).sort((a, b) => b.percentile - a.percentile)
  const compatibility = {
    verified_direct: 'Established primary', verified_versatile: 'Established secondary', inferred: 'Statistically inferred',
  }[item.compatibility.status] ?? item.compatibility.status
  return <dialog ref={dialog} className="recruitment-analysis panel" aria-labelledby="recruitment-player-title"
    onCancel={event => { event.preventDefault(); close() }}>
    <header className="recruitment-analysis-header panel-heading">
      <h2 id="recruitment-player-title">{row.player.display_name}</h2>
      <button className="button" onClick={close}>Close analysis</button>
    </header>
    <div className="recruitment-analysis-body" tabIndex={0} aria-label="Player analysis details">
      <section aria-label="Player overview">
        <p>{row.club} · {row.competition} · {row.season}</p>
        <dl className="recruitment-stat-grid">
          <div><dt>Recorded position</dt><dd>{item.position_evidence?.primary_position ?? role(row.position)}</dd></div>
          <div><dt>Age</dt><dd>{ageLabel(row)}</dd></div>
          <div><dt>Minutes played</dt><dd>{number(row.minutes)}</dd></div>
          <div><dt>Market valuation</dt><dd><EligibleEstimate item={row.eligible_valuation} /></dd></div>
        </dl>
      </section>
      <section><h3>Recruitment summary</h3>
        <dl className="recruitment-stat-grid">
          <div><dt>Recruitment score</dt><dd>{item.score.toFixed(1)} / 100</dd></div>
          <div><dt>Original recruitment rank</dt><dd>{item.rank}</dd></div>
          <div><dt>Reference cohort</dt><dd>{analysis?.reference_count ?? 'N/A'}</dd></div>
          <div><dt>Position compatibility</dt><dd>{compatibility}</dd></div>
        </dl>
      </section>
      {analysis && <>
        <section>
          <h3>{analysis.template} performance radar</h3>
          <p className="data-note">Percentiles on a 0–100 scale against {analysis.reference_count} compatible profiles. Unavailable axes are omitted.</p>
          <ComparisonRadar rows={[row]} analysis={analysis} />
        </section>
        {usable.length >= 2 && <section className="recruitment-card-grid" aria-label="Statistical strengths and weaknesses">
          {[{ label: 'Highest percentile metrics', metric: usable[0] },
            { label: 'Lowest percentile metrics', metric: usable[usable.length - 1] }].map(({ label, metric }) =>
            <div className="recruitment-stat-card" key={label}><h3>{label}</h3>
              <dl><dt>{metric.name}</dt><dd>{number(metric.percentile)} percentile</dd></dl>
              <progress max={100} value={metric.percentile} aria-label={label} />
            </div>)}
        </section>}
        <details>
          <summary>Radar metrics and availability</summary>
          <table className="recruitment-metric-table"><thead><tr>{['Metric', 'Raw value', 'Unit', 'Percentile', 'Observed profiles', 'Status']
            .map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{analysis.metrics.map(metric => {
              const observation = metric.values[0]
              return <tr key={metric.id}><th scope="row">{metric.name}</th>
                <td>{number(observation.value)}</td><td>{metric.unit}</td>
                <td>{number(observation.percentile)}</td><td>{metric.reference_count}</td>
                <td>{observation.value === null ? 'Missing' : observation.percentile === null ? 'Raw only' : 'Available'}</td>
              </tr>
            })}</tbody>
          </table>
        </details>
      </>}
      <section><h3>Recruitment score breakdown</h3>
        <div className="recruitment-card-grid">{item.attributes.map(attribute => <section className="recruitment-stat-card" key={attribute.name}>
          <h4>{labels[attribute.name] ?? attribute.name}</h4>
          <dl className="recruitment-stat-grid"><div><dt>Attribute score</dt><dd>{attribute.score.toFixed(1)} / 100</dd></div>
            <div><dt>Priority weight</dt><dd>{(attribute.weight * 100).toFixed(1)}%</dd></div></dl>
          <progress max={100} value={attribute.score} aria-label={labels[attribute.name] ?? attribute.name} />
          <table className="recruitment-metric-table"><thead><tr>{['Metric', 'Raw value', 'Percentile', 'Reference profiles']
            .map(label => <th scope="col" key={label}>{label}</th>)}</tr></thead>
            <tbody>{attribute.metrics.map(metric => <tr key={metric.key}><th scope="row">{metric.name}</th>
              <td>{number(metric.value)} {metric.unit}</td><td>{metric.percentile.toFixed(1)}</td><td>{metric.reference_count}</td>
            </tr>)}</tbody>
          </table>
        </section>)}</div>
      </section>
      <section><h3>Season exposure</h3>
        <div className="recruitment-card-grid">{Object.entries(exposureGroups)
          .filter(([group]) => row.position === 'goalkeeper' ? ['Goalkeeping', 'Passing'].includes(group) : group !== 'Goalkeeping')
          .map(([group, fields]) => <section className="recruitment-stat-card" key={group}>
            <h4>{group}</h4><dl className="recruitment-stat-grid">{fields.map(key => <div key={key}>
              <dt>{key}</dt><dd>{item.exposure[key] == null ? 'N/A' : number(item.exposure[key])}</dd>
            </div>)}</dl>
          </section>)}</div>
      </section>
      <section><h3>Position evidence and limitations</h3><p>{item.compatibility.explanation}</p>
        {!!item.position_evidence?.distribution.length && <ul>{item.position_evidence.distribution.map(position =>
          <li key={position.position}>{position.position}: {position.starts} starts ({(position.share * 100).toFixed(1)}%)</li>)}</ul>}
        <p className="data-note">Statistics cover the entire club-season. Percentiles describe measured performance within this cohort.</p>
      </section>
    </div>
    <footer className="recruitment-analysis-footer row-actions">
      <Link className="button" to={profileLink(row)} state={{ profileOrigin: pathname }}>View full player profile</Link>
      <SaveButton playerId={row.player.id} />
      <button className="button primary" disabled={!canCompare} onClick={onCompare}>Add to comparison</button>
    </footer>
  </dialog>
}
