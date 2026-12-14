import { useEffect, useState } from 'react'

export function useDebounced<T>(value: T, delay = 280) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = window.setTimeout(() => setSettled(value), delay)
    return () => window.clearTimeout(timer)
  }, [value, delay])
  return settled
}

export function validCutoff(value: string) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || value < '1800-01-01') return false
  const date = new Date(value)
  return Number.isFinite(date.getTime()) && date.toISOString().slice(0, 10) === value
}
