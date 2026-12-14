import { useId, useState } from 'react'
import { Search } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api'
import type { Performance } from '../api'
import { ageLabel } from '../format'
import { useDebounced } from '../search'

export function PlayerSearch({ label = 'Search players', onSelect, onText, value }: {
  label?: string; onSelect: (row: Performance) => void; onText?: (text: string) => void; value?: string
}) {
  const [local, setLocal] = useState('')
  const text = value ?? local
  const term = useDebounced(text.trim())
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const id = useId()
  const query = useQuery({
    queryKey: ['suggestions', open && term === text.trim() ? term : null],
    enabled: open && term.length > 0 && term === text.trim(),
    queryFn: ({ signal }) => api.search({ q: term, limit: 8 }, signal),
  })
  const options = term === text.trim() ? query.data?.results ?? [] : []
  const expanded = open && Boolean(text.trim())
  const choose = (row: Performance) => {
    setOpen(false)
    setActive(-1)
    if (value === undefined) setLocal('')
    onSelect(row)
  }
  return (
    <div className="search-field" onBlur={(event) => {
      if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false)
    }}>
      <div className="search-input">
        <Search size={17} aria-hidden />
        <input role="combobox" aria-label={label} aria-autocomplete="list" aria-expanded={expanded}
          aria-controls={expanded ? id : undefined}
          aria-activedescendant={expanded && active >= 0 && options[active] ? `${id}-${active}` : undefined}
          placeholder={label} value={text} maxLength={100} onFocus={() => setOpen(true)}
          onChange={(event) => {
            setLocal(event.target.value); onText?.(event.target.value); setOpen(true); setActive(-1)
          }}
          onKeyDown={(event) => {
            if (event.key === 'Escape') { setOpen(false); setActive(-1) }
            if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
              event.preventDefault(); setOpen(true)
              if (options.length) setActive((current) => event.key === 'ArrowDown'
                ? (current + 1) % options.length
                : current <= 0 ? options.length - 1 : current - 1)
            }
            if (event.key === 'Enter' && expanded) {
              if (options[active]) { event.preventDefault(); choose(options[active]) }
              else setOpen(false)
            }
          }} />
        <kbd aria-hidden>↵</kbd>
      </div>
      {expanded && <div className="suggestion-panel">
        <div role="listbox" id={id} aria-label={label}>
          {options.map((row, index) => (
            <div role="option" key={row.profile_id} id={`${id}-${index}`} aria-selected={active === index}
              className={active === index ? 'suggestion active' : 'suggestion'}
              onMouseMove={() => setActive(index)} onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(row)}>
              <strong>{row.player.display_name} <span>— {row.season}</span></strong>
              <small>{row.club} · {ageLabel(row)} · {row.competition} · #{row.profile_id}</small>
            </div>
          ))}
        </div>
        {options.length === 0 && <div className="suggestion-status" role="status">
          {term !== text.trim() || query.isFetching ? 'Searching profiles…'
            : query.isError ? query.error.message : 'No matching profiles.'}
        </div>}
      </div>}
    </div>
  )
}

