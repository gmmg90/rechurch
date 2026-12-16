import { useQuery } from '@tanstack/react-query'
import { FileText } from 'lucide-react'
import {
  Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { contiApi } from '../../api/client'
import { formatEur } from './ContiGiroconti'

export const MESI = ['Gennaio', 'Febbraio', 'Marzo', 'Aprile', 'Maggio', 'Giugno', 'Luglio',
  'Agosto', 'Settembre', 'Ottobre', 'Novembre', 'Dicembre']

const pad = (n: number) => String(n).padStart(2, '0')

/** Primo e ultimo giorno del mese, in formato ISO. */
export function limitiMese(anno: number, mese: number): [string, string] {
  const ultimo = new Date(anno, mese, 0).getDate()
  return [`${anno}-${pad(mese)}-01`, `${anno}-${pad(mese)}-${pad(ultimo)}`]
}

/** Selettore del mese: 0 = tutto l'anno. */
export function SelettoreMese({ mese, onChange, className = '' }: {
  mese: number; onChange: (m: number) => void; className?: string
}) {
  return (
    <select
      value={mese}
      onChange={e => onChange(Number(e.target.value))}
      className={`px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300 ${className}`}
      title="Mese"
      aria-label="Mese"
    >
      <option value={0}>Tutto l'anno</option>
      {MESI.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}
    </select>
  )
}

const num = (v: number | string) => Number(v)
const compatto = (v: number) =>
  new Intl.NumberFormat('it-IT', { notation: 'compact', maximumFractionDigits: 1 }).format(v)

/** I 12 mesi dell'anno: grafico e tabella con riporto, entrate, uscite e saldo di fine mese. */
export function MesiTab({ anno, cassa, onApriMese }: {
  anno: number; cassa: string; onApriMese: (mese: number) => void
}) {
  const { data, isLoading } = useQuery({
    queryKey: ['situazione', 'mesi', anno, cassa],
    queryFn: () => contiApi.mesi(anno, cassa || undefined),
  })
  if (isLoading || !data) {
    return <div className="bg-white rounded-2xl border border-gray-100 p-8 text-center text-sm text-gray-400">Caricamento…</div>
  }
  const oggi = new Date()
  const futuro = (m: number) => anno > oggi.getFullYear() || (anno === oggi.getFullYear() && m > oggi.getMonth() + 1)
  const righe = data.mesi.map(m => ({
    ...m,
    nome: MESI[m.mese - 1],
    breve: MESI[m.mese - 1].slice(0, 3),
    e: num(m.entrate),
    u: num(m.uscite),
    giro: num(m.giro_in) - num(m.giro_out),
    rip: num(m.riporto) + num(m.apertura),
    saldo: num(m.saldo_finale),
  }))
  const tot = righe.reduce((a, r) => ({ e: a.e + r.e, u: a.u + r.u, giro: a.giro + r.giro }), { e: 0, u: 0, giro: 0 })
  const grafico = righe.map(r => ({ ...r, saldo: futuro(r.mese) && r.e === 0 && r.u === 0 && r.giro === 0 ? null : r.saldo }))

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-4 sm:p-5">
        <h2 className="font-semibold text-gray-800 mb-3">Andamento mensile {anno}</h2>
        <div className="h-64 sm:h-72">
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={grafico} margin={{ top: 5, right: 8, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" vertical={false} />
              <XAxis dataKey="breve" tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={{ stroke: '#e5e7eb' }} />
              <YAxis tickFormatter={compatto} tick={{ fontSize: 12, fill: '#6b7280' }} tickLine={false} axisLine={false} width={48} />
              <Tooltip
                formatter={(v, nome) => [formatEur(Number(v)), String(nome)]}
                labelFormatter={(_l, p) => (p?.[0]?.payload as { nome?: string } | undefined)?.nome ?? ''}
                contentStyle={{ borderRadius: 12, border: '1px solid #e5e7eb', fontSize: 13 }}
              />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Bar dataKey="e" name="Entrate" fill="#16a34a" radius={[4, 4, 0, 0]} maxBarSize={28} />
              <Bar dataKey="u" name="Uscite" fill="#dc2626" radius={[4, 4, 0, 0]} maxBarSize={28} />
              <Line dataKey="saldo" name="Saldo fine mese" stroke="#4f46e5" strokeWidth={2.5} dot={{ r: 3 }} connectNulls={false} type="monotone" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
        {/* Telefono */}
        <div className="md:hidden divide-y divide-gray-50">
          {righe.map(r => (
            <div key={r.mese} className={`px-4 py-3 flex items-center gap-3 ${futuro(r.mese) ? 'opacity-50' : ''}`}>
              <button onClick={() => onApriMese(r.mese)} className="flex-1 min-w-0 text-left">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-medium text-gray-800">{r.nome}</span>
                  <span className={`text-sm font-semibold tabular-nums ${r.saldo >= 0 ? 'text-gray-900' : 'text-red-600'}`}>{formatEur(r.saldo)}</span>
                </div>
                <p className="text-[11px] text-gray-500 mt-0.5 tabular-nums">
                  riporto {formatEur(r.rip)} · <span className="text-green-600">+{formatEur(r.e)}</span> · <span className="text-red-600">−{formatEur(r.u)}</span>
                  {r.giro !== 0 && <> · giro {formatEur(r.giro)}</>}
                </p>
              </button>
              <a href={contiApi.meseUrl(anno, r.mese, cassa || undefined)} target="_blank" rel="noreferrer"
                title={`PDF di ${r.nome}`} className="p-2 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-lg">
                <FileText size={16} />
              </a>
            </div>
          ))}
        </div>

        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-gray-500 border-b border-gray-100">
                <th className="px-4 py-2.5 font-medium">Mese</th>
                <th className="px-4 py-2.5 font-medium text-right">Saldo al 1°</th>
                <th className="px-4 py-2.5 font-medium text-right">Entrate</th>
                <th className="px-4 py-2.5 font-medium text-right">Uscite</th>
                <th className="px-4 py-2.5 font-medium text-right">Giroconti</th>
                <th className="px-4 py-2.5 font-medium text-right">Saldo fine mese</th>
                <th className="px-4 py-2.5 w-28"></th>
              </tr>
            </thead>
            <tbody>
              {righe.map(r => (
                <tr key={r.mese} className={`border-b border-gray-50 hover:bg-gray-50 ${futuro(r.mese) ? 'text-gray-400' : ''}`}>
                  <td className="px-4 py-2">
                    <button onClick={() => onApriMese(r.mese)} className="font-medium text-gray-800 hover:text-indigo-700 hover:underline">
                      {r.nome}
                    </button>
                  </td>
                  <td className="px-4 py-2 text-right tabular-nums text-gray-600">{formatEur(r.rip)}</td>
                  <td className="px-4 py-2 text-right tabular-nums text-green-600">{formatEur(r.e)}</td>
                  <td className="px-4 py-2 text-right tabular-nums text-red-600">{formatEur(r.u)}</td>
                  <td className="px-4 py-2 text-right tabular-nums text-gray-500">{formatEur(r.giro)}</td>
                  <td className={`px-4 py-2 text-right tabular-nums font-semibold ${r.saldo >= 0 ? 'text-gray-800' : 'text-red-600'}`}>{formatEur(r.saldo)}</td>
                  <td className="px-4 py-2 text-right">
                    <a href={contiApi.meseUrl(anno, r.mese, cassa || undefined)} target="_blank" rel="noreferrer"
                      className="inline-flex items-center gap-1 px-2 py-1 text-xs border border-gray-200 rounded-lg text-gray-600 hover:bg-white">
                      <FileText size={13} /> PDF
                    </a>
                  </td>
                </tr>
              ))}
              <tr className="bg-gray-50 font-semibold">
                <td className="px-4 py-2.5 text-gray-700">Anno {anno}</td>
                <td className="px-4 py-2.5 text-right tabular-nums">{formatEur(righe[0].rip)}</td>
                <td className="px-4 py-2.5 text-right tabular-nums text-green-700">{formatEur(tot.e)}</td>
                <td className="px-4 py-2.5 text-right tabular-nums text-red-700">{formatEur(tot.u)}</td>
                <td className="px-4 py-2.5 text-right tabular-nums text-gray-600">{formatEur(tot.giro)}</td>
                <td className="px-4 py-2.5 text-right tabular-nums text-indigo-700">{formatEur(righe[11].saldo)}</td>
                <td></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="px-4 sm:px-5 py-2 text-[11px] text-gray-400">
          Ogni mese parte dal saldo di fine del mese precedente; gennaio dal riporto dell'anno prima. Tocca un mese per vederne i movimenti.
        </p>
      </div>
    </div>
  )
}
