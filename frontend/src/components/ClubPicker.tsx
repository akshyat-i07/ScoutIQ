import { useEffect, useId, useState } from 'react'
import { ChevronDown, X } from 'lucide-react'

export function ClubPicker({ clubs, value, onChange }: {
  clubs: [number, string][]; value: string; onChange: (id: string) => void
}) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [active, setActive] = useState(0)
  const id = useId()
  const selected = clubs.find(([key]) => String(key) === value)?.[1]
  const matches = clubs.filter(([, name]) => name.toLowerCase().includes(search.trim().toLowerCase()))
  const activeId = matches[active] && id + '-' + matches[active][0]
  useEffect(() => {
    const option = open && activeId ? document.getElementById(activeId) : null
    const list = option?.parentElement
    if (!option || !list) return
    const item = option.getBoundingClientRect()
    const bounds = list.getBoundingClientRect()
    if (item.top < bounds.top) list.scrollTop -= bounds.top - item.top
    else if (item.bottom > bounds.bottom) list.scrollTop += item.bottom - bounds.bottom
  }, [activeId, open])
  function choose(key: number) {
    onChange(String(key))
    setOpen(false)
    setSearch('')
  }
  return <div className="explore-club" onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setOpen(false)
  }}>
    <label htmlFor={id}>Club</label>
    <div className="search-input scouting-club-trigger">
      <input id={id} role="combobox" aria-expanded={open} aria-controls={open ? id + '-options' : undefined}
        aria-autocomplete="list" aria-activedescendant={open ? activeId : undefined}
        placeholder="Search clubs" title={!open ? selected : undefined} value={open ? search : selected ?? (value ? `Club ${value}` : '')}
        onFocus={() => { setSearch(''); setActive(0); setOpen(true) }}
        onClick={() => { if (!open) { setSearch(''); setActive(0); setOpen(true) } }}
        onChange={event => { setSearch(event.target.value); setActive(0); setOpen(true) }}
        onKeyDown={event => {
          if (event.key === 'Escape') { event.stopPropagation(); setOpen(false) }
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            event.preventDefault()
            setOpen(true)
            setActive(index => Math.max(0, Math.min(matches.length - 1, index + (event.key === 'ArrowDown' ? 1 : -1))))
          }
          if (event.key === 'Enter' && open && matches[active]) { event.preventDefault(); choose(matches[active][0]) }
        }} />
      {value ? <button type="button" className="clear-search" aria-label="Clear club" onClick={() => { onChange(''); setSearch('') }}>
        <X size={14} aria-hidden />
      </button> : <ChevronDown size={15} aria-hidden />}
    </div>
    {open && <div className="suggestion-panel explore-club-options" role="listbox" id={id + '-options'} aria-label="Clubs">
      {matches.length ? matches.map(([key, name], index) => <div role="option" id={id + '-' + key} key={key}
        aria-selected={index === active} className={index === active ? 'suggestion active' : 'suggestion'}
        onPointerMove={() => setActive(index)} onMouseDown={event => event.preventDefault()} onClick={() => choose(key)}>
        {name}
      </div>) : <p className="suggestion-status" role="status">No matching clubs.</p>}
    </div>}
  </div>
}
