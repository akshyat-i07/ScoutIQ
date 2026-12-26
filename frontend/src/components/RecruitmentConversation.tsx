import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { ArrowUp, Copy, Crosshair, Goal, Plus, RotateCcw, Shield, Sparkles, Waypoints } from 'lucide-react'
import { api } from '../api'
import type { AssistantPending, RecruitmentRequest, RecruitmentResult } from '../api'
import { dateLabel, money } from '../format'

const storageKey = 'scoutiq:recruitment-conversation:v1'
const draftKey = storageKey + ':draft'
const examples = [
  { title: 'Clinical striker', prompt: 'Find a goalscoring striker under €30M.', icon: Crosshair },
  { title: 'Creative midfielder', prompt: 'Find creative central midfielders aged 21–25.', icon: Waypoints },
  { title: 'Defensive specialist', prompt: 'Find a centre-back with strong aerial ability.', icon: Shield },
  { title: 'Modern goalkeeper', prompt: 'Find a goalkeeper with strong shot stopping and long-pass completion.', icon: Goal },
]
const priorityLabels = ['Not required', 'Low', 'Medium', 'High', 'Essential']

interface Conversation {
  turns: { request: string; response: string; notes: string[]; code?: string }[]
  pending: string[]
  concepts?: Record<string, string>
  focus?: string | null
  pendingQuestion?: string
  clarification?: AssistantPending
}
const empty = (): Conversation => ({ turns: [], pending: [] })

function restore(): Conversation {
  try { return JSON.parse(sessionStorage.getItem(storageKey) ?? 'null') ?? empty() }
  catch { return empty() }
}

interface Props {
  previous?: RecruitmentRequest
  position?: string
  leagues?: string[]
  clubs: { id: number; name: string }[]
  labels: Record<string, string>
  onResults: (state: RecruitmentRequest, results: RecruitmentResult) => void
  onReset: () => void
}

export function RecruitmentConversation({ previous, position, leagues, clubs, labels, onResults, onReset }: Props) {
  const [conversation, setConversation] = useState(restore)
  const [message, setMessage] = useState(() => {
    try { return sessionStorage.getItem(draftKey) ?? '' } catch { return '' }
  })
  const [processingMessage, setProcessingMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [cancelled, setCancelled] = useState(false)
  const [error, setError] = useState('')
  const [failed, setFailed] = useState('')
  const [copied, setCopied] = useState<number>()
  const active = useRef<AbortController | null>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const history = useRef<HTMLOListElement>(null)
  const followTail = useRef(true)
  useEffect(() => {
    try {
      if (message) sessionStorage.setItem(draftKey, message)
      else sessionStorage.removeItem(draftKey)
    } catch { /* The current draft remains editable. */ }
  }, [message])
  useEffect(() => () => { active.current?.abort(); active.current = null }, [])
  useEffect(() => {
    if (history.current && followTail.current) history.current.scrollTop = history.current.scrollHeight
  }, [conversation, busy, error])
  useLayoutEffect(() => {
    if (!input.current) return
    input.current.style.height = 'auto'
    input.current.style.height = Math.min(input.current.scrollHeight, 156) + 'px'
  }, [message])

  function remember(next: Conversation) {
    setConversation(next)
    try { sessionStorage.setItem(storageKey, JSON.stringify(next)) } catch { /* Current session still works. */ }
  }

  function cancel() {
    setCancelled(Boolean(active.current))
    active.current?.abort()
    active.current = null
    setBusy(false)
  }

  async function send(draft = message) {
    const instruction = draft.trim()
    if (!instruction || active.current) return
    const controller = new AbortController()
    active.current = controller
    setCancelled(false)
    setProcessingMessage(instruction)
    setBusy(true)
    setError('')
    setFailed('')
    try {
      const reply = await api.assistant(instruction, previous, conversation.pending, controller.signal, {
        concepts: conversation.concepts, focus: conversation.focus, pending_question: conversation.pendingQuestion,
        pending: conversation.clarification,
      })
      if (active.current !== controller) return
      if (reply.state && reply.results) onResults(reply.state, reply.results)
      const notes = [...new Set([...reply.questions, ...reply.unsupported, ...reply.ambiguous,
        ...reply.proxies, ...reply.assumptions])].filter(note => !reply.summary.includes(note))
      const outsideScope = reply.code === 'out_of_scope'
      const pending = outsideScope ? conversation.pending : [...conversation.pending, instruction]
      remember({
        turns: [...conversation.turns, { request: instruction, response: reply.summary,
          notes, code: reply.code }].slice(-12),
        pending: reply.status === 'completed' ? [] : pending.length > 3 ? [pending[0], ...pending.slice(-2)] : pending,
        concepts: reply.state ? reply.concepts : conversation.concepts,
        focus: reply.state ? reply.focus : conversation.focus,
        pendingQuestion: outsideScope ? conversation.pendingQuestion : reply.status === 'completed' ? undefined : (reply.questions[0] ?? reply.summary).slice(0, 300),
        clarification: outsideScope ? conversation.clarification : reply.pending ?? undefined,
      })
      setMessage('')
    } catch (failure) {
      if (active.current !== controller) return
      setError(failure instanceof Error ? failure.message : 'The recruitment assistant could not complete this request.')
      setFailed(failure instanceof Error && 'retryable' in failure && failure.retryable === false ? '' : instruction)
    } finally {
      if (active.current === controller) {
        active.current = null
        setBusy(false)
      }
    }
  }

  const club = clubs.find(item => item.id === previous?.club_id)?.name
  const primary = Object.entries(previous?.priorities ?? {}).sort(([, a], [, b]) => b - a)[0]?.[0]
  const suggestions = previous ? [
    previous.max_age != null && previous.max_age > 0 ? `Lower the maximum age to ${previous.max_age - 1}.` : 'Limit the search to players aged 24 or younger.',
    previous.max_value_eur != null || previous.min_value_eur != null ? 'Remove the valuation restriction.' : 'Set the maximum market value to €30M.',
    primary && previous.priorities[primary] < 4
      ? `Make ${labels[primary] ?? primary} essential for this ${position?.toLowerCase() ?? previous.position} search.`
      : `Raise the minimum playing time to ${Math.min(previous.min_minutes + 300, 5000).toLocaleString()} minutes.`,
  ] : []
  return <section className="panel recruitment-conversation" aria-label="Recruitment conversation">
    <div className="assistant-workspace-heading"><span><Sparkles size={17} aria-hidden /> ScoutIQ AI</span>
      <button type="button" className="button" onClick={() => {
        cancel()
        setCancelled(false)
        setMessage('')
        setError('')
        setFailed('')
        setCopied(undefined)
        followTail.current = true
        remember(empty())
        onReset()
        input.current?.focus()
      }}><Plus size={16} aria-hidden /> New search</button>
    </div>
    {conversation.turns.length === 0 && !busy && !error && <div className="assistant-welcome">
      <div className="assistant-emblem"><Sparkles size={27} aria-hidden /></div>
      <h2>Find your next signing.</h2>
      <p>Describe the player you need. ScoutIQ will search, analyse and rank matching profiles.</p>
      <div className="assistant-examples">
      {examples.map(({ title, prompt, icon: Icon }) => <button key={title} type="button" className="assistant-example" disabled={busy}
        onClick={() => { setMessage(prompt); input.current?.focus() }}><Icon size={19} aria-hidden /><strong>{title}</strong><span>{prompt}</span></button>)}
      </div>
    </div>}
    {(conversation.turns.length > 0 || busy) && <ol ref={history} className="assistant-turns" aria-label="Conversation history" tabIndex={0}
      onScroll={event => {
        const list = event.currentTarget
        followTail.current = list.scrollHeight - list.scrollTop - list.clientHeight < 48
      }}>
      {conversation.turns.map((turn, index) => <li key={index} className="assistant-turn">
        <div className="assistant-user"><strong>You</strong><p>{turn.request}</p></div>
        <div className="assistant-reply"><Sparkles size={18} aria-hidden /><div>
          <strong>ScoutIQ AI</strong><p>{turn.response}</p>
          {turn.notes.length > 0 && <ul>{turn.notes.map((note, i) => <li key={i}>{note}</li>)}</ul>}
          <button type="button" className="button assistant-copy" onClick={async () => {
            try {
              await navigator.clipboard.writeText([turn.response, ...turn.notes].join('\n'))
              setCopied(index)
            } catch { setCopied(-1) }
          }}><Copy size={14} aria-hidden /> {copied === index ? 'Copied' : 'Copy response'}</button>
          {copied === -1 && index === conversation.turns.length - 1 && <small role="status">Clipboard unavailable. Select the text to copy it.</small>}
        </div></div>
      </li>)}
      {busy && <li className="assistant-turn">
        <div className="assistant-user"><strong>You</strong><p>{processingMessage}</p></div>
        <div className="assistant-reply" role="status"><Sparkles size={18} aria-hidden /><div>
          <span className="assistant-dots" aria-hidden><i /><i /><i /></span>
          <p>Processing your brief and checking the historical recruitment data.</p>
        </div></div>
      </li>}
    </ol>}
    {!busy && Boolean(conversation.clarification?.choices.length) && <div className="row-actions assistant-suggestions">
      {conversation.clarification?.choices.map(choice => <button key={choice} type="button" className="button"
        onClick={() => choice === 'Continue without it' ? void send(choice) : input.current?.focus()}>{choice}</button>)}
    </div>}
    {!busy && previous && !conversation.clarification && <div className="row-actions assistant-suggestions" aria-label="Suggested follow-ups">
      {suggestions.map(suggestion => <button key={suggestion} type="button" className="button"
        onClick={() => { setMessage(suggestion); input.current?.focus() }}>{suggestion}</button>)}
    </div>}
    <form className="assistant-composer" onSubmit={event => { event.preventDefault(); void send() }}>
      <div className="assistant-composer-input">
        <textarea aria-label={previous ? 'Refine your search' : 'Describe the player you need'} placeholder="Describe your ideal player..."
          ref={input} value={message} onChange={event => setMessage(event.target.value)} rows={1}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              void send()
            }
          }}
          maxLength={1500} disabled={busy} required />
        <button type="submit" hidden={busy} className="button primary" aria-label="Send" disabled={busy || !message.trim()}><ArrowUp size={18} aria-hidden /></button>
        {busy && <button type="button" className="button" onClick={cancel}>Cancel request</button>}
      </div>
      <small className="assistant-dataset">Historical dataset</small>
    </form>
    {cancelled && <p className="data-note" role="status">Request cancelled. Your draft is available to send again.</p>}
    {error && <div className="row-actions"><p className="inline-error" role="alert">{error}</p>
      {failed && <button type="button" className="button" onClick={() => { setMessage(failed); void send(failed) }}><RotateCcw size={15} aria-hidden /> Retry request</button>}
    </div>}
    {previous && <details className="scouting-disclosure assistant-requirements">
      <summary>Applied requirements for the displayed search</summary>
      <ul className="assistant-requirement-chips">
        <li>{position ?? previous.position} · {previous.season} · {previous.min_minutes}+ minutes</li>
        {leagues && <li>{leagues.join(', ')}</li>}
        {club && <li>Club {club}</li>}
        {previous.nationality && <li>Nationality {previous.nationality}</li>}
        {previous.min_age != null && <li>Minimum age {previous.min_age}</li>}
        {previous.max_age != null && <li>Maximum age {previous.max_age}</li>}
        {previous.min_value_eur != null && <li>Minimum market estimate {money(previous.min_value_eur)}</li>}
        {previous.max_value_eur != null && <li>Maximum market estimate {money(previous.max_value_eur)}</li>}
        {previous.valuation_as_of && <li>Valuation as of {dateLabel(previous.valuation_as_of)}</li>}
        <li>{previous.limit} recommendations per page</li>
        {Object.entries(previous.priorities).map(([name, priority]) => <li key={name}>
          {labels[name] ?? name} · {priorityLabels[priority]}
        </li>)}
      </ul>
    </details>}
  </section>
}
