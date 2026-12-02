import { useQuery } from '@tanstack/react-query'
import { statsApi, type AnniPresenti } from '../api/client'

/** Anni in cui ci sono registrazioni (sacramenti ed eventi), dal più recente. */
export function useAnniPresenti() {
  return useQuery({ queryKey: ['anni-presenti'], queryFn: statsApi.anni, staleTime: 5 * 60_000 })
}

/**
 * Menu a tendina per scegliere un anno tra quelli presenti.
 * `value` vuoto = tutti gli anni. L'anno in corso è sempre proposto.
 */
export function AnnoSelect({
  anni,
  value,
  onChange,
  tutti = 'Tutti gli anni',
  className = '',
}: {
  anni: number[] | undefined
  value: string
  onChange: (value: string) => void
  tutti?: string | null
  className?: string
}) {
  const corrente = new Date().getFullYear()
  const elenco = Array.from(new Set([corrente, ...(anni ?? []), ...(value ? [Number(value)] : [])]))
    .sort((a, b) => b - a)
  return (
    <select
      value={value}
      onChange={e => onChange(e.target.value)}
      aria-label="Anno"
      title="Anno"
      className={`px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300 ${className}`}
    >
      {tutti !== null && <option value="">{tutti}</option>}
      {elenco.map(a => <option key={a} value={a}>{a}</option>)}
    </select>
  )
}

export type { AnniPresenti }
