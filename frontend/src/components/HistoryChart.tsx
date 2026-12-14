import { useState } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { Valuation } from '../api'
import { dateLabel, money, valuationSourceLabel } from '../format'
import { Status } from './Ui'

export function HistoryChart({ observations }: { observations: Valuation[] }) {
  const providers = [...new Set(observations.map((observation) => observation.provider))]
  const [choice, setChoice] = useState('')
  const provider = providers.includes(choice) ? choice : providers[0]
  const series = observations.filter((observation) => observation.provider === provider)
    .sort((a, b) => a.observed_on.localeCompare(b.observed_on))
  if (!series.length) return <Status empty="No valuation observations are available." />
  return <div className="history-body">
    {providers.length > 1 && <label className="inline-field">Chart provider<select value={provider} onChange={(event) => setChoice(event.target.value)}>
      {providers.map((source) => <option key={source} value={source}>{valuationSourceLabel(source)}</option>)}
    </select></label>}
    {series.length >= 2 && <div className="chart" role="img" aria-label={`EUR valuation estimates over time from ${valuationSourceLabel(provider)}. Exact figures are in the table below.`}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={series} margin={{ left: 16, right: 18, top: 12, bottom: 8 }}>
          <CartesianGrid stroke="#303640" vertical={false} />
          <XAxis dataKey="observed_on" tickFormatter={dateLabel} tick={{ fill: '#9ca3af', fontSize: 11 }} />
          <YAxis tickFormatter={(value: number) => `€${new Intl.NumberFormat('en', { notation: 'compact' }).format(value)}`} tick={{ fill: '#9ca3af', fontSize: 11 }} />
          <Tooltip labelFormatter={(value) => dateLabel(String(value))} formatter={(value) => [money(Number(value)), 'Estimate']} contentStyle={{ background: '#1b2028', borderColor: '#303640' }} />
          <Line type="linear" dataKey="amount_eur" stroke="#4ade80" strokeWidth={2} isAnimationActive={false} dot={{ r: 4 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>}
    <div className="table-scroll" tabIndex={0} role="region" aria-label="Valuation observations"><table><thead><tr><th scope="col">Observed</th><th scope="col">Provider</th><th scope="col">Estimated value</th></tr></thead>
      <tbody>{[...series].reverse().map((item, index) => <tr key={`${item.observed_on}-${item.release}-${index}`}><td>{dateLabel(item.observed_on)}</td><td>{valuationSourceLabel(item.provider)}<small className="cell-note">{item.release}</small></td><td>{money(item.amount_eur)}</td></tr>)}</tbody>
    </table></div>
  </div>
}
