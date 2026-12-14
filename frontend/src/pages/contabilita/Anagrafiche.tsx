import { useRef, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Download, FileSpreadsheet, Upload, X } from 'lucide-react'
import toast from 'react-hot-toast'
import {
  contabilitaApi, importAnagraficheApi,
  type CategoriaContabile, type Fornitore, type EsitoImportAnagrafiche, type TipoAnagrafica,
} from '../../api/client'
import { erroreApi } from '../../utils/date'

const inputCls = 'w-full px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300'

function Finestra({ titolo, onClose, children, larga = false }: {
  titolo: string; onClose: () => void; children: React.ReactNode; larga?: boolean
}) {
  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-0 sm:p-4" onClick={onClose}>
      <div className={`bg-white w-full ${larga ? 'sm:max-w-3xl' : 'sm:max-w-md'} max-h-[92vh] overflow-y-auto rounded-t-2xl sm:rounded-2xl p-5`}
        onClick={e => e.stopPropagation()} role="dialog" aria-modal="true" aria-label={titolo}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-gray-800">{titolo}</h3>
          <button onClick={onClose} className="p-1 text-gray-400 hover:text-gray-600" aria-label="Chiudi"><X size={18} /></button>
        </div>
        {children}
      </div>
    </div>
  )
}

// ── Creazione rapida dal modulo del movimento ───────────────────────────────

/** Nuova categoria del tipo del movimento (entrata o uscita); restituisce quella creata. */
export function NuovaCategoriaRapida({ tipo, onCreata, onClose }: {
  tipo: 'entrata' | 'uscita'
  onCreata: (c: CategoriaContabile) => void
  onClose: () => void
}) {
  const qc = useQueryClient()
  const [nome, setNome] = useState('')
  const [colore, setColore] = useState(tipo === 'entrata' ? '#16a34a' : '#dc2626')
  const crea = useMutation({
    mutationFn: () => contabilitaApi.createCategoria({ nome: nome.trim(), tipo, colore, note: '' }),
    onSuccess: c => { qc.invalidateQueries({ queryKey: ['categorie'] }); toast.success(`Categoria "${c.nome}" creata`); onCreata(c) },
    onError: e => toast.error(erroreApi(e, 'Categoria non creata')),
  })
  return (
    <Finestra titolo={`Nuova categoria di ${tipo}`} onClose={onClose}>
      <form onSubmit={e => { e.preventDefault(); if (nome.trim()) crea.mutate() }} className="space-y-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Nome</label>
          <input autoFocus value={nome} onChange={e => setNome(e.target.value)} className={inputCls}
            placeholder={tipo === 'entrata' ? 'Es. Offerte domenicali' : 'Es. Utenze'} />
        </div>
        <div className="flex items-center gap-3">
          <label className="text-xs font-medium text-gray-600">Colore</label>
          <input type="color" value={colore} onChange={e => setColore(e.target.value)} className="h-9 w-14 rounded border border-gray-200" />
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">Annulla</button>
          <button type="submit" disabled={!nome.trim() || crea.isPending}
            className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
            {crea.isPending ? 'Salvataggio…' : 'Crea e usa'}
          </button>
        </div>
      </form>
    </Finestra>
  )
}

/** Nuovo fornitore con i dati essenziali; restituisce quello creato. */
export function NuovoFornitoreRapido({ onCreato, onClose }: {
  onCreato: (f: Fornitore) => void
  onClose: () => void
}) {
  const qc = useQueryClient()
  const [f, setF] = useState({ nome: '', partita_iva: '', telefono: '', email: '' })
  const crea = useMutation({
    mutationFn: () => contabilitaApi.createFornitore({
      nome: f.nome.trim(), partita_iva: f.partita_iva.trim(), telefono: f.telefono.trim(),
      email: f.email.trim(), indirizzo: '', note: '',
    }),
    onSuccess: x => { qc.invalidateQueries({ queryKey: ['fornitori'] }); toast.success(`Fornitore "${x.nome}" creato`); onCreato(x) },
    onError: e => toast.error(erroreApi(e, 'Fornitore non creato')),
  })
  return (
    <Finestra titolo="Nuovo fornitore" onClose={onClose}>
      <form onSubmit={e => { e.preventDefault(); if (f.nome.trim()) crea.mutate() }} className="space-y-3">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Nome o ragione sociale</label>
          <input autoFocus value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} className={inputCls} />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Partita IVA / CF</label>
            <input value={f.partita_iva} onChange={e => setF({ ...f, partita_iva: e.target.value })} className={inputCls} />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Telefono</label>
            <input value={f.telefono} onChange={e => setF({ ...f, telefono: e.target.value })} className={inputCls} />
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Email</label>
          <input type="email" value={f.email} onChange={e => setF({ ...f, email: e.target.value })} className={inputCls} />
        </div>
        <p className="text-[11px] text-gray-400">Indirizzo e note si aggiungono dopo, dalla scheda Fornitori.</p>
        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={onClose} className="px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">Annulla</button>
          <button type="submit" disabled={!f.nome.trim() || crea.isPending}
            className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
            {crea.isPending ? 'Salvataggio…' : 'Crea e usa'}
          </button>
        </div>
      </form>
    </Finestra>
  )
}

// ── Import da Excel / CSV ───────────────────────────────────────────────────

const ETICHETTA: Record<TipoAnagrafica, { plurale: string; colonne: string; doppioni: string }> = {
  categorie: { plurale: 'categorie', colonne: 'nome, tipo (entrata o uscita), colore, note', doppioni: 'Le categorie già presenti non vengono duplicate.' },
  fornitori: { plurale: 'fornitori', colonne: 'nome, partita_iva, indirizzo, telefono, email, note', doppioni: 'I fornitori già presenti non vengono duplicati.' },
}

const STATO: Record<string, { testo: string; cls: string }> = {
  nuova: { testo: 'Nuova', cls: 'bg-green-100 text-green-700' },
  presente: { testo: 'Già presente', cls: 'bg-gray-100 text-gray-600' },
  errore: { testo: 'Errore', cls: 'bg-red-100 text-red-700' },
}

export function ImportaAnagrafiche({ tipo, onClose }: { tipo: TipoAnagrafica; onClose: () => void }) {
  const qc = useQueryClient()
  const fileRef = useRef<HTMLInputElement>(null)
  const [file, setFile] = useState<File | null>(null)
  const [esito, setEsito] = useState<EsitoImportAnagrafiche | null>(null)
  const et = ETICHETTA[tipo]

  const anteprima = useMutation({
    mutationFn: (f: File) => importAnagraficheApi.importa(tipo, f, true),
    onSuccess: setEsito,
    onError: e => { setEsito(null); toast.error(erroreApi(e, 'File non leggibile')) },
  })
  const importa = useMutation({
    mutationFn: () => importAnagraficheApi.importa(tipo, file as File, false),
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: [tipo] })
      toast.success(`${r.conteggio.nuova} ${et.plurale} importat${tipo === 'categorie' ? 'e' : 'i'}`)
      onClose()
    },
    onError: e => toast.error(erroreApi(e, 'Import non riuscito')),
  })

  const scegli = (f: File | undefined) => {
    if (!f) return
    setFile(f); setEsito(null); anteprima.mutate(f)
  }

  return (
    <Finestra titolo={`Importa ${et.plurale} da Excel`} onClose={onClose} larga>
      <ol className="text-sm text-gray-600 space-y-1 mb-4 list-decimal pl-5">
        <li>
          Scarica il <a href={importAnagraficheApi.modelloUrl(tipo)} className="text-indigo-600 font-medium hover:underline inline-flex items-center gap-1">
            <Download size={14} /> modello Excel</a> e compilalo, oppure usa un tuo file con le colonne: <i>{et.colonne}</i>.
        </li>
        <li>Carica il file (.xlsx o .csv): vedrai l'anteprima prima di salvare.</li>
        <li>{et.doppioni}</li>
      </ol>

      <div
        onClick={() => fileRef.current?.click()}
        onDragOver={e => e.preventDefault()}
        onDrop={e => { e.preventDefault(); scegli(e.dataTransfer.files[0]) }}
        className="border-2 border-dashed border-gray-200 rounded-xl p-5 text-center cursor-pointer hover:border-indigo-300 hover:bg-indigo-50/30 transition-colors"
      >
        <FileSpreadsheet size={26} className="mx-auto text-gray-400 mb-1" />
        <p className="text-sm text-gray-700">{file ? file.name : 'Trascina qui il file o clicca per sceglierlo'}</p>
        <p className="text-xs text-gray-400">Excel .xlsx o CSV, massimo 5 MB</p>
        <input ref={fileRef} type="file" accept=".xlsx,.xlsm,.csv,.txt" className="hidden"
          onChange={e => { scegli(e.target.files?.[0]); e.target.value = '' }} />
      </div>

      {anteprima.isPending && <p className="text-sm text-gray-400 mt-4">Lettura del file…</p>}

      {esito && (
        <div className="mt-4">
          <div className="flex flex-wrap gap-2 mb-3 text-xs font-medium">
            <span className="px-2 py-1 rounded-full bg-green-100 text-green-700">{esito.conteggio.nuova} da importare</span>
            <span className="px-2 py-1 rounded-full bg-gray-100 text-gray-600">{esito.conteggio.presente} già presenti</span>
            {esito.conteggio.errore > 0 && <span className="px-2 py-1 rounded-full bg-red-100 text-red-700">{esito.conteggio.errore} con errori (saltate)</span>}
          </div>
          <div className="border border-gray-100 rounded-xl overflow-x-auto max-h-72 overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-gray-50">
                <tr className="text-left text-gray-500">
                  <th className="px-3 py-2 font-medium">Riga</th>
                  <th className="px-3 py-2 font-medium">Nome</th>
                  <th className="px-3 py-2 font-medium">{tipo === 'categorie' ? 'Tipo' : 'P. IVA'}</th>
                  <th className="px-3 py-2 font-medium">Esito</th>
                </tr>
              </thead>
              <tbody>
                {esito.righe.map(r => (
                  <tr key={r.riga} className="border-t border-gray-50">
                    <td className="px-3 py-2 text-gray-400 tabular-nums">{r.riga}</td>
                    <td className="px-3 py-2 text-gray-800">{r.valori.nome || '—'}</td>
                    <td className="px-3 py-2 text-gray-600">{(tipo === 'categorie' ? r.valori.tipo : r.valori.partita_iva) || '—'}</td>
                    <td className="px-3 py-2">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-xs font-semibold ${STATO[r.stato].cls}`}>{STATO[r.stato].testo}</span>
                      {r.messaggio && <span className="block text-[11px] text-gray-500 mt-0.5">{r.messaggio}</span>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="flex justify-end gap-2 mt-5">
        <button onClick={onClose} className="px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">Annulla</button>
        <button
          onClick={() => importa.mutate()}
          disabled={!esito || esito.conteggio.nuova === 0 || importa.isPending}
          className="inline-flex items-center gap-2 px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
          <Upload size={15} />
          {importa.isPending ? 'Importazione…' : esito ? `Importa ${esito.conteggio.nuova}` : 'Importa'}
        </button>
      </div>
    </Finestra>
  )
}
