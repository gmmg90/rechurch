import { Plus, Trash2 } from 'lucide-react'
import type { DatiDiocesani, VoceFuoriCassa } from '../api/client'

/** Dati del rendiconto diocesano in forma modificabile (stringhe). */
export interface BozzaDiocesana {
  codice_fiscale: string
  cpae_data: string
  cpae_verbale: string
  crediti: VoceFuoriCassa[]
  debiti: VoceFuoriCassa[]
  titoli: VoceFuoriCassa[]
}

export const bozzaDiocesana = (d?: DatiDiocesani | null): BozzaDiocesana => ({
  codice_fiscale: d?.codice_fiscale ?? '',
  cpae_data: d?.cpae_data ?? '',
  cpae_verbale: d?.cpae_verbale ?? '',
  crediti: d?.crediti ?? [],
  debiti: d?.debiti ?? [],
  titoli: d?.titoli ?? [],
})

/** Valori da inviare all'API (vuoti → null, righe vuote scartate dal server). */
export const datiDiocesani = (b: BozzaDiocesana): DatiDiocesani => ({
  codice_fiscale: b.codice_fiscale.trim() || null,
  cpae_data: b.cpae_data || null,
  cpae_verbale: b.cpae_verbale.trim() || null,
  crediti: b.crediti,
  debiti: b.debiti,
  titoli: b.titoli,
})

const inputCls =
  'w-full px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300'

const ELENCHI = [
  { k: 'crediti', titolo: 'Crediti', aiuto: 'Debitore, motivo, eventuale scadenza' },
  { k: 'debiti', titolo: 'Debiti', aiuto: 'Prestiti, mutui, debiti per lavori o forniture: creditore, motivo, scadenza' },
  { k: 'titoli', titolo: 'Titoli', aiuto: 'BTP, BOT, buoni postali, fondi… (valore nominale al 31/12)' },
] as const

function Elenco({ titolo, aiuto, righe, onChange }: {
  titolo: string; aiuto: string; righe: VoceFuoriCassa[]; onChange: (r: VoceFuoriCassa[]) => void
}) {
  const totale = righe.reduce((s, r) => s + (Number(String(r.importo).replace(',', '.')) || 0), 0)
  const set = (i: number, campo: keyof VoceFuoriCassa, v: string) =>
    onChange(righe.map((r, j) => j === i ? { ...r, [campo]: v } : r))
  return (
    <div className="border border-gray-100 rounded-xl p-3">
      <div className="flex items-baseline justify-between gap-2 mb-1">
        <p className="text-xs font-semibold text-gray-700">{titolo}</p>
        <p className="text-xs text-gray-500 tabular-nums">
          {totale.toLocaleString('it-IT', { style: 'currency', currency: 'EUR' })}
        </p>
      </div>
      <p className="text-[11px] text-gray-400 mb-2">{aiuto}</p>
      <div className="space-y-2">
        {righe.map((r, i) => (
          <div key={i} className="flex gap-2">
            <input className={`${inputCls} flex-1 min-w-0`} placeholder="Descrizione" value={r.descrizione}
              onChange={e => set(i, 'descrizione', e.target.value)} />
            <input className={`${inputCls} w-28 text-right`} placeholder="Importo" inputMode="decimal"
              value={String(r.importo ?? '')} onChange={e => set(i, 'importo', e.target.value.replace(',', '.'))} />
            <button type="button" title="Togli" onClick={() => onChange(righe.filter((_, j) => j !== i))}
              className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg">
              <Trash2 size={15} />
            </button>
          </div>
        ))}
      </div>
      <button type="button" onClick={() => onChange([...righe, { descrizione: '', importo: '' }])}
        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-indigo-600 hover:text-indigo-800">
        <Plus size={13} /> Aggiungi
      </button>
    </div>
  )
}

/** Campi "Dati per il rendiconto diocesano": intestazione del modulo e voci fuori cassa. */
export default function DatiRendiconto({ value, onChange, nota }: {
  value: BozzaDiocesana; onChange: (v: BozzaDiocesana) => void; nota?: string
}) {
  const set = <K extends keyof BozzaDiocesana>(k: K, v: BozzaDiocesana[K]) => onChange({ ...value, [k]: v })
  return (
    <div className="space-y-3">
      {nota && <p className="text-xs text-gray-500">{nota}</p>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
        <label className="block">
          <span className="text-[11px] text-gray-500">Codice fiscale dell'ente</span>
          <input className={inputCls} value={value.codice_fiscale} maxLength={20}
            onChange={e => set('codice_fiscale', e.target.value.toUpperCase())} />
        </label>
        <label className="block">
          <span className="text-[11px] text-gray-500">Approvato dal C.P.A.E. il</span>
          <input type="date" className={inputCls} value={value.cpae_data}
            onChange={e => set('cpae_data', e.target.value)} />
        </label>
        <label className="block">
          <span className="text-[11px] text-gray-500">Verbale n.</span>
          <input className={inputCls} value={value.cpae_verbale} maxLength={30}
            onChange={e => set('cpae_verbale', e.target.value)} />
        </label>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-2">
        {ELENCHI.map(({ k, titolo, aiuto }) => (
          <Elenco key={k} titolo={titolo} aiuto={aiuto} righe={value[k]} onChange={r => set(k, r)} />
        ))}
      </div>
    </div>
  )
}
