import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowRight, Lock, LockOpen, FileText, Plus, Pencil, Trash2, Landmark, Banknote, X } from 'lucide-react'
import toast from 'react-hot-toast'
import {
  contiApi, type ContoFinanziario, type ContoInput, type Giroconto, type GirocontoInput, type TipoConto,
} from '../../api/client'
import { useAuth } from '../../contexts/AuthContext'
import { useChiese } from '../../components/ChiesaSelect'
import { erroreApi } from '../../utils/date'

export const formatEur = (v: number | string | null | undefined) =>
  new Intl.NumberFormat('it-IT', { style: 'currency', currency: 'EUR' }).format(Number(v ?? 0))

const oggi = () => new Date().toISOString().slice(0, 10)
const inputCls = 'w-full px-3 py-2 border border-gray-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300'

const TIPI: { value: TipoConto; label: string }[] = [
  { value: 'contanti', label: 'Contanti' },
  { value: 'banca', label: 'Conto bancario' },
  { value: 'postale', label: 'Conto postale' },
  { value: 'altro', label: 'Altro' },
]

/** Anni contabili con dati (più quello in corso), con lo stato di chiusura. */
export function useAnniContabili() {
  return useQuery({ queryKey: ['anni-contabili'], queryFn: contiApi.anni, staleTime: 60_000 })
}

/** Conti visibili all'utente (per un utente di una chiesa: solo quelli della sua chiesa). */
export function useConti() {
  return useQuery({ queryKey: ['conti'], queryFn: () => contiApi.list(), staleTime: 30_000 })
}

/** Invalida tutto ciò che dipende da movimenti, giroconti e conti. */
export function useInvalidaContabilita() {
  const qc = useQueryClient()
  return () => {
    ;['movimenti', 'contabilita-riepilogo', 'situazione', 'conti', 'giroconti', 'anni-contabili']
      .forEach(k => qc.invalidateQueries({ queryKey: [k] }))
  }
}

/** Selettore dell'anno contabile (🔒 = anno chiuso). */
export function SelettoreAnno({ anno, onChange, className = '' }: {
  anno: number; onChange: (a: number) => void; className?: string
}) {
  const { data } = useAnniContabili()
  const anni = data?.anni ?? [{ anno, chiuso: false }]
  const elenco = anni.some(a => a.anno === anno) ? anni : [{ anno, chiuso: false }, ...anni]
  return (
    <select
      value={anno}
      onChange={e => onChange(Number(e.target.value))}
      className={`px-3 py-2 border border-gray-200 rounded-lg text-sm font-semibold bg-white focus:outline-none focus:ring-2 focus:ring-indigo-300 ${className}`}
      title="Anno contabile"
      aria-label="Anno contabile"
    >
      {elenco.map(a => (
        <option key={a.anno} value={a.anno}>{a.anno}{a.chiuso ? ' 🔒 chiuso' : ''}</option>
      ))}
    </select>
  )
}

/** Situazione dei conti nell'anno: riporto, entrate, uscite, giroconti, saldo finale. */
const NOMI_MESI = ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio',
  'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre']

export function SituazioneConti({ anno, cassa, mese = 0 }: { anno: number; cassa: string; mese?: number }) {
  const { hasRole, chiesaUtente } = useAuth()
  const invalida = useInvalidaContabilita()
  const { data: sit, isLoading } = useQuery({
    queryKey: ['situazione', anno, cassa, mese],
    queryFn: () => contiApi.situazione(anno, cassa || undefined, mese || undefined),
  })
  const annoCorrente = new Date().getFullYear()

  const chiudi = useMutation({
    mutationFn: () => contiApi.chiudiAnno(anno),
    onSuccess: () => { invalida(); toast.success(`Anno ${anno} chiuso: riporto definitivo`) },
    onError: e => toast.error(erroreApi(e, 'Chiusura non riuscita')),
  })
  const riapri = useMutation({
    mutationFn: () => contiApi.riapriAnno(anno),
    onSuccess: () => { invalida(); toast.success(`Anno ${anno} riaperto`) },
    onError: e => toast.error(erroreApi(e, 'Riapertura non riuscita')),
  })

  if (isLoading || !sit) return <div className="bg-white rounded-2xl border border-gray-100 p-5 mb-6 text-sm text-gray-400">Caricamento situazione…</div>

  const t = sit.totali
  const giro = (v: { giro_in: number | string; giro_out: number | string }) => Number(v.giro_in) - Number(v.giro_out)
  const riporto = (v: { riporto: number | string; apertura: number | string }) => Number(v.riporto) + Number(v.apertura)
  const puoChiudere = hasRole('admin', 'economo') && chiesaUtente === null && !sit.chiuso && anno < annoCorrente
  const piuCasse = sit.casse.length > 1

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 mb-6">
      <div className="flex flex-wrap items-center gap-2 justify-between px-4 sm:px-5 py-3 border-b border-gray-100">
        <div className="flex items-center gap-2">
          <h2 className="font-semibold text-gray-800">Situazione conti {mese ? `${NOMI_MESI[mese - 1]} ` : ''}{anno}</h2>
          {sit.chiuso ? (
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-full px-2 py-0.5"
              title={sit.chiuso_il ? `Chiuso il ${new Date(sit.chiuso_il).toLocaleDateString('it-IT')}${sit.chiuso_da ? ` da ${sit.chiuso_da}` : ''}` : undefined}>
              <Lock size={12} /> chiuso
            </span>
          ) : (
            <span className="text-xs text-gray-500 bg-gray-100 rounded-full px-2 py-0.5">
              {anno === annoCorrente ? 'in corso' : 'aperto'}
            </span>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          {mese > 0 && (
            <a href={contiApi.meseUrl(anno, mese, cassa || undefined)} target="_blank" rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border border-gray-200 rounded-lg hover:bg-gray-50">
              <FileText size={15} /> PDF di {NOMI_MESI[mese - 1]}
            </a>
          )}
          <a href={contiApi.rendicontoUrl(anno, cassa || undefined)} target="_blank" rel="noreferrer"
            title="Rendiconto amministrativo annuale sul modulo diocesano"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border border-gray-200 rounded-lg hover:bg-gray-50">
            <FileText size={15} /> Rendiconto {anno} PDF
          </a>
          {puoChiudere && (
            <button
              onClick={() => {
                if (confirm(`Chiudere l'anno ${anno}?\n\nMovimenti e giroconti del ${anno} non saranno più modificabili e il riporto al ${anno + 1} diventa definitivo. Solo un amministratore può riaprirlo.`)) chiudi.mutate()
              }}
              disabled={chiudi.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm bg-amber-600 text-white rounded-lg hover:bg-amber-700 disabled:opacity-50">
              <Lock size={15} /> Chiudi anno {anno}
            </button>
          )}
          {sit.chiuso && hasRole('admin') && (
            <button
              onClick={() => { if (confirm(`Riaprire l'anno ${anno}? I suoi movimenti torneranno modificabili e il riporto al ${anno + 1} potrà cambiare.`)) riapri.mutate() }}
              disabled={riapri.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm border border-amber-300 text-amber-800 rounded-lg hover:bg-amber-50 disabled:opacity-50">
              <LockOpen size={15} /> Riapri
            </button>
          )}
        </div>
      </div>

      {/* Telefono: una scheda per conto */}
      <div className="md:hidden divide-y divide-gray-50">
        {sit.casse.map(c => (
          <div key={c.chiesa_id ?? 'p'} className="px-4 py-2">
            {piuCasse && <p className="pt-1 pb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">{c.cassa}</p>}
            {c.conti.map(k => (
              <div key={k.conto_id} className="py-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-sm font-medium text-gray-800 min-w-0">
                    {k.tipo === 'contanti' ? <Banknote size={14} className="text-gray-400 shrink-0" /> : <Landmark size={14} className="text-gray-400 shrink-0" />}
                    <span className="truncate">{k.nome}</span>
                  </span>
                  <span className={`text-sm font-semibold tabular-nums ${Number(k.saldo_finale) >= 0 ? 'text-gray-900' : 'text-red-600'}`}>{formatEur(k.saldo_finale)}</span>
                </div>
                <p className="text-[11px] text-gray-500 mt-0.5 tabular-nums">
                  riporto {formatEur(riporto(k))} · <span className="text-green-600">+{formatEur(k.entrate)}</span> · <span className="text-red-600">−{formatEur(k.uscite)}</span>
                  {giro(k) !== 0 && <> · giro {formatEur(giro(k))}</>}
                </p>
              </div>
            ))}
          </div>
        ))}
        <div className="px-4 py-3 bg-gray-50 flex items-center justify-between">
          <span className="text-sm font-semibold text-gray-700">{piuCasse ? 'Totale parrocchia' : 'Totale'}</span>
          <span className="text-right">
            <span className="block text-sm font-bold tabular-nums text-indigo-700">{formatEur(t.saldo_finale)}</span>
            <span className="block text-[11px] text-gray-500 tabular-nums">riporto {formatEur(riporto(t))}</span>
          </span>
        </div>
      </div>

      <div className="hidden md:block overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-gray-500 border-b border-gray-100">
              <th className="px-4 py-2.5 font-medium">Conto</th>
              <th className="px-4 py-2.5 font-medium text-right">{mese ? `Saldo 1/${mese}` : 'Riporto 1/1'}</th>
              <th className="px-4 py-2.5 font-medium text-right">Entrate</th>
              <th className="px-4 py-2.5 font-medium text-right">Uscite</th>
              <th className="px-4 py-2.5 font-medium text-right">Giroconti</th>
              <th className="px-4 py-2.5 font-medium text-right">{mese ? 'Saldo fine mese' : 'Saldo 31/12'}</th>
            </tr>
          </thead>
          <tbody>
            {sit.casse.map(c => (
              <CassaRighe key={c.chiesa_id ?? 'p'} cassa={c} mostraTitolo={piuCasse} giro={giro} riporto={riporto} />
            ))}
            <tr className="bg-gray-50 font-semibold">
              <td className="px-4 py-2.5 text-gray-700">{piuCasse ? 'Totale parrocchia' : 'Totale'}</td>
              <td className="px-4 py-2.5 text-right tabular-nums">{formatEur(riporto(t))}</td>
              <td className="px-4 py-2.5 text-right tabular-nums text-green-700">{formatEur(t.entrate)}</td>
              <td className="px-4 py-2.5 text-right tabular-nums text-red-700">{formatEur(t.uscite)}</td>
              <td className="px-4 py-2.5 text-right tabular-nums text-gray-600">{formatEur(giro(t))}</td>
              <td className="px-4 py-2.5 text-right tabular-nums text-indigo-700">{formatEur(t.saldo_finale)}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="px-4 sm:px-5 py-2 text-[11px] text-gray-400">
        {mese
          ? `Il saldo al 1° ${NOMI_MESI[mese - 1]} è quello di fine mese precedente (a gennaio, il riporto dell'anno prima).`
          : "Il riporto è il saldo al 31/12 dell'anno precedente (per un conto aperto durante l'anno, il saldo iniziale)."}
        {" "}I giroconti spostano denaro tra conti: non sono entrate né uscite.
      </p>
    </div>
  )
}

function CassaRighe({ cassa, mostraTitolo, giro, riporto }: {
  cassa: import('../../api/client').SituazioneCassa
  mostraTitolo: boolean
  giro: (v: { giro_in: number | string; giro_out: number | string }) => number
  riporto: (v: { riporto: number | string; apertura: number | string }) => number
}) {
  return (
    <>
      {mostraTitolo && (
        <tr className="border-b border-gray-50">
          <td colSpan={6} className="px-4 pt-3 pb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">{cassa.cassa}</td>
        </tr>
      )}
      {cassa.conti.map(k => (
        <tr key={k.conto_id} className="border-b border-gray-50">
          <td className="px-4 py-2 text-gray-800">
            <span className="inline-flex items-center gap-1.5">
              {k.tipo === 'contanti' ? <Banknote size={14} className="text-gray-400" /> : <Landmark size={14} className="text-gray-400" />}
              {k.nome}{!k.attivo && <span className="text-xs text-gray-400"> (chiuso)</span>}
            </span>
          </td>
          <td className="px-4 py-2 text-right tabular-nums text-gray-600">{formatEur(riporto(k))}</td>
          <td className="px-4 py-2 text-right tabular-nums text-green-600">{formatEur(k.entrate)}</td>
          <td className="px-4 py-2 text-right tabular-nums text-red-600">{formatEur(k.uscite)}</td>
          <td className="px-4 py-2 text-right tabular-nums text-gray-500">{formatEur(giro(k))}</td>
          <td className={`px-4 py-2 text-right tabular-nums font-semibold ${Number(k.saldo_finale) >= 0 ? 'text-gray-800' : 'text-red-600'}`}>{formatEur(k.saldo_finale)}</td>
        </tr>
      ))}
    </>
  )
}

/** Select di un conto raggruppato per cassa. */
export function ContoSelect({ value, onChange, conti, disabled, vuota, className = inputCls }: {
  value: string
  onChange: (v: string) => void
  conti: { id: number; nome: string; cassa: string; attivo?: boolean }[]
  disabled?: boolean
  vuota?: string
  className?: string
}) {
  const gruppi = useMemo(() => {
    const m = new Map<string, typeof conti>()
    conti.forEach(c => { if (!m.has(c.cassa)) m.set(c.cassa, []); m.get(c.cassa)!.push(c) })
    return [...m.entries()]
  }, [conti])
  return (
    <select value={value} onChange={e => onChange(e.target.value)} disabled={disabled} className={className}>
      {vuota !== undefined && <option value="">{vuota}</option>}
      {gruppi.length === 1
        ? gruppi[0][1].map(c => <option key={c.id} value={c.id}>{c.nome}</option>)
        : gruppi.map(([cassa, cs]) => (
          <optgroup key={cassa} label={cassa}>
            {/* la cassa anche nel testo: a menu chiuso si vede solo l'opzione scelta */}
            {cs.map(c => <option key={c.id} value={c.id}>{c.nome} — {cassa}</option>)}
          </optgroup>
        ))}
    </select>
  )
}

// ── Giroconti ─────────────────────────────────────────────────────────────────

export function GirocontiTab({ anno, cassa, annoChiuso }: { anno: number; cassa: string; annoChiuso: boolean }) {
  const invalida = useInvalidaContabilita()
  const [modale, setModale] = useState<Giroconto | 'nuovo' | null>(null)
  const { data: giroconti = [], isLoading } = useQuery({
    queryKey: ['giroconti', anno, cassa],
    queryFn: () => contiApi.listGiroconti({ anno, cassa: cassa || undefined }),
  })
  const elimina = useMutation({
    mutationFn: (id: number) => contiApi.deleteGiroconto(id),
    onSuccess: () => { invalida(); toast.success('Giroconto eliminato') },
    onError: e => toast.error(erroreApi(e, 'Eliminazione non riuscita')),
  })

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
      <div className="p-4 border-b border-gray-100 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-gray-500">
          Versamenti in banca, prelievi e bonifici tra conti (anche tra una chiesa e la parrocchia). Non sono entrate né uscite.
        </p>
        <button
          onClick={() => setModale('nuovo')}
          disabled={annoChiuso}
          title={annoChiuso ? `Il ${anno} è chiuso` : undefined}
          className="flex items-center gap-2 bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
          <Plus size={16} /> Nuovo giroconto
        </button>
      </div>
      {isLoading ? (
        <div className="p-8 text-center text-gray-400">Caricamento...</div>
      ) : giroconti.length === 0 ? (
        <div className="p-8 text-center text-gray-400">Nessun giroconto nel {anno}</div>
      ) : (
        <ul className="divide-y divide-gray-50">
          {giroconti.map(g => (
            <li key={g.id} className="px-4 py-3 flex flex-col sm:flex-row sm:items-center gap-2">
              <span className="text-sm text-gray-500 w-24 shrink-0">{new Date(g.data).toLocaleDateString('it-IT')}</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm text-gray-800 flex flex-wrap items-center gap-1.5">
                  <span>{g.conto_da_nome}</span><ArrowRight size={14} className="text-gray-400" /><span>{g.conto_a_nome}</span>
                </p>
                {g.descrizione && <p className="text-xs text-gray-500 truncate">{g.descrizione}</p>}
              </div>
              <span className="font-semibold tabular-nums text-gray-800">{formatEur(g.importo)}</span>
              <div className="flex gap-1 justify-end w-20">
                {g.anno_chiuso ? (
                  <Lock size={15} className="text-amber-600" aria-label="Anno chiuso" />
                ) : (<>
                  <button onClick={() => setModale(g)} className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded" title="Modifica"><Pencil size={15} /></button>
                  <button onClick={() => { if (confirm('Eliminare questo giroconto?')) elimina.mutate(g.id) }}
                    className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded" title="Elimina"><Trash2 size={15} /></button>
                </>)}
              </div>
            </li>
          ))}
        </ul>
      )}
      {modale && <GirocontoModal giroconto={modale === 'nuovo' ? null : modale} anno={anno} onClose={() => setModale(null)} />}
    </div>
  )
}

function GirocontoModal({ giroconto, anno, onClose }: { giroconto: Giroconto | null; anno: number; onClose: () => void }) {
  const invalida = useInvalidaContabilita()
  const { data: propri = [] } = useConti()
  const { data: destinazioni = [] } = useQuery({ queryKey: ['conti-destinazioni'], queryFn: contiApi.destinazioni })
  const dataDefault = anno === new Date().getFullYear() ? oggi() : `${anno}-12-31`
  const [f, setF] = useState({
    data: giroconto?.data ?? dataDefault,
    importo: giroconto ? String(giroconto.importo) : '',
    da: giroconto ? String(giroconto.conto_da_id) : '',
    a: giroconto ? String(giroconto.conto_a_id) : '',
    descrizione: giroconto?.descrizione ?? '',
  })
  const origini = propri.filter(c => c.attivo || String(c.id) === f.da)
  const arrivi = destinazioni.filter(c => String(c.id) !== f.da)

  const salva = useMutation({
    mutationFn: () => {
      const d: GirocontoInput = {
        data: f.data, importo: f.importo.replace(',', '.'), conto_da_id: Number(f.da), conto_a_id: Number(f.a),
        descrizione: f.descrizione.trim() || null,
      }
      return giroconto ? contiApi.updateGiroconto(giroconto.id, d) : contiApi.createGiroconto(d)
    },
    onSuccess: () => { invalida(); toast.success('Giroconto registrato'); onClose() },
    onError: e => toast.error(erroreApi(e, 'Salvataggio non riuscito')),
  })
  const valido = f.data && Number(f.importo.replace(',', '.')) > 0 && f.da && f.a && f.da !== f.a

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-0 sm:p-4" onClick={onClose}>
      <div className="bg-white w-full sm:max-w-lg rounded-t-2xl sm:rounded-2xl p-5 space-y-4" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-gray-800">{giroconto ? 'Modifica giroconto' : 'Nuovo giroconto'}</h3>
          <button onClick={onClose} className="p-1 text-gray-400 hover:text-gray-600" aria-label="Chiudi"><X size={18} /></button>
        </div>
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Data</label>
            <input type="date" value={f.data} onChange={e => setF({ ...f, data: e.target.value })} className={inputCls} />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Importo (€)</label>
            <input inputMode="decimal" value={f.importo} onChange={e => setF({ ...f, importo: e.target.value })} placeholder="0,00" className={inputCls} />
          </div>
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Da (esce da)</label>
          <ContoSelect value={f.da} onChange={v => setF({ ...f, da: v })} conti={origini} vuota="— Scegli il conto —" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">A (entra in)</label>
          <ContoSelect value={f.a} onChange={v => setF({ ...f, a: v })} conti={arrivi} vuota="— Scegli il conto —" />
        </div>
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Descrizione</label>
          <input value={f.descrizione} onChange={e => setF({ ...f, descrizione: e.target.value })} placeholder="Es. versamento offerte domenicali" className={inputCls} />
        </div>
        <div className="flex gap-3 justify-end pt-1">
          <button onClick={onClose} className="px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">Annulla</button>
          <button onClick={() => salva.mutate()} disabled={!valido || salva.isPending}
            className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
            {salva.isPending ? 'Salvataggio…' : 'Salva'}
          </button>
        </div>
      </div>
    </div>
  )
}

// ── Conti ─────────────────────────────────────────────────────────────────────

export function ContiTab() {
  const { hasRole, chiesaUtente } = useAuth()
  const invalida = useInvalidaContabilita()
  const { data: conti = [], isLoading } = useConti()
  const [modale, setModale] = useState<ContoFinanziario | 'nuovo' | null>(null)
  const puoGestire = hasRole('admin', 'economo')
  const elimina = useMutation({
    mutationFn: (id: number) => contiApi.delete(id),
    onSuccess: () => { invalida(); toast.success('Conto eliminato') },
    onError: e => toast.error(erroreApi(e, 'Eliminazione non riuscita')),
  })
  const gruppi = useMemo(() => {
    const m = new Map<string, ContoFinanziario[]>()
    conti.forEach(c => { if (!m.has(c.cassa)) m.set(c.cassa, []); m.get(c.cassa)!.push(c) })
    return [...m.entries()]
  }, [conti])

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden">
      <div className="p-4 border-b border-gray-100 flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-gray-500">
          Ogni cassa ha il suo contante e i suoi conti bancari. Il saldo iniziale è quello alla data indicata
          (es. l'estratto conto al 1° gennaio).
        </p>
        {puoGestire && (
          <button onClick={() => setModale('nuovo')}
            className="flex items-center gap-2 bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-indigo-700">
            <Plus size={16} /> Nuovo conto
          </button>
        )}
      </div>
      {isLoading ? <div className="p-8 text-center text-gray-400">Caricamento...</div> : gruppi.map(([cassa, cs]) => (
        <div key={cassa}>
          {(gruppi.length > 1 || chiesaUtente === null) && (
            <p className="px-4 pt-4 pb-1 text-xs font-semibold uppercase tracking-wide text-gray-500">{cassa}</p>
          )}
          <ul className="divide-y divide-gray-50">
            {cs.map(c => (
              <li key={c.id} className="px-4 py-3 flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg bg-gray-100 flex items-center justify-center shrink-0">
                  {c.tipo === 'contanti' ? <Banknote size={18} className="text-gray-500" /> : <Landmark size={18} className="text-gray-500" />}
                </div>
                <div className="flex-1 min-w-0">
                  <p className={`text-sm font-medium ${c.attivo ? 'text-gray-800' : 'text-gray-400 line-through'}`}>{c.nome}</p>
                  <p className="text-xs text-gray-400 truncate">
                    {TIPI.find(t => t.value === c.tipo)?.label}
                    {c.iban ? ` · ${c.iban}` : ''}
                    {Number(c.saldo_iniziale) ? ` · iniziale ${formatEur(c.saldo_iniziale)}${c.data_saldo_iniziale ? ` al ${new Date(c.data_saldo_iniziale).toLocaleDateString('it-IT')}` : ''}` : ''}
                  </p>
                </div>
                <div className="text-right">
                  <p className={`text-sm font-semibold tabular-nums ${Number(c.saldo_attuale) >= 0 ? 'text-gray-800' : 'text-red-600'}`}>{formatEur(c.saldo_attuale)}</p>
                  <p className="text-[11px] text-gray-400">saldo oggi</p>
                </div>
                {puoGestire && (
                  <div className="flex gap-1">
                    <button onClick={() => setModale(c)} className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded" title="Modifica"><Pencil size={15} /></button>
                    {c.movimenti === 0 && (
                      <button onClick={() => { if (confirm(`Eliminare il conto "${c.nome}"?`)) elimina.mutate(c.id) }}
                        className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded" title="Elimina"><Trash2 size={15} /></button>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </div>
      ))}
      {modale && <ContoModal conto={modale === 'nuovo' ? null : modale} onClose={() => setModale(null)} />}
    </div>
  )
}

function ContoModal({ conto, onClose }: { conto: ContoFinanziario | null; onClose: () => void }) {
  const invalida = useInvalidaContabilita()
  const { chiesaUtente } = useAuth()
  const { data: chiese = [] } = useChiese()
  const [f, setF] = useState({
    nome: conto?.nome ?? '',
    tipo: (conto?.tipo ?? 'banca') as TipoConto,
    cassa: conto ? (conto.chiesa_id ? String(conto.chiesa_id) : '') : (chiesaUtente ? String(chiesaUtente) : ''),
    iban: conto?.iban ?? '',
    saldo: conto ? String(conto.saldo_iniziale ?? '0') : '0',
    dataSaldo: conto?.data_saldo_iniziale ?? `${new Date().getFullYear()}-01-01`,
    attivo: conto?.attivo ?? true,
  })
  const salva = useMutation({
    mutationFn: () => {
      const d: ContoInput = {
        nome: f.nome.trim(), tipo: f.tipo, iban: f.iban.trim() || null,
        saldo_iniziale: f.saldo.replace(',', '.') || '0', data_saldo_iniziale: f.dataSaldo || null, attivo: f.attivo,
      }
      if (conto) return contiApi.update(conto.id, d)
      return contiApi.create({ ...d, chiesa_id: f.cassa ? Number(f.cassa) : null })
    },
    onSuccess: () => { invalida(); toast.success('Conto salvato'); onClose() },
    onError: e => toast.error(erroreApi(e, 'Salvataggio non riuscito')),
  })

  return (
    <div className="fixed inset-0 z-50 bg-black/40 flex items-end sm:items-center justify-center p-0 sm:p-4" onClick={onClose}>
      <div className="bg-white w-full sm:max-w-lg rounded-t-2xl sm:rounded-2xl p-5 space-y-4" onClick={e => e.stopPropagation()}>
        <div className="flex items-center justify-between">
          <h3 className="font-semibold text-gray-800">{conto ? 'Modifica conto' : 'Nuovo conto'}</h3>
          <button onClick={onClose} className="p-1 text-gray-400 hover:text-gray-600" aria-label="Chiudi"><X size={18} /></button>
        </div>
        {!conto && chiese.length > 0 && (
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Cassa</label>
            <select value={f.cassa} onChange={e => setF({ ...f, cassa: e.target.value })} disabled={chiesaUtente !== null} className={inputCls}>
              {chiesaUtente === null && <option value="">Cassa della parrocchia</option>}
              {chiese.map(c => <option key={c.id} value={c.id}>{c.nome}</option>)}
            </select>
          </div>
        )}
        <div className="grid grid-cols-2 gap-3">
          <div className="col-span-2 sm:col-span-1">
            <label className="block text-xs font-medium text-gray-600 mb-1">Nome</label>
            <input value={f.nome} onChange={e => setF({ ...f, nome: e.target.value })} placeholder="Es. BCC conto corrente" className={inputCls} />
          </div>
          <div className="col-span-2 sm:col-span-1">
            <label className="block text-xs font-medium text-gray-600 mb-1">Tipo</label>
            <select value={f.tipo} onChange={e => setF({ ...f, tipo: e.target.value as TipoConto })} className={inputCls}>
              {TIPI.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
        </div>
        {f.tipo !== 'contanti' && (
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">IBAN (facoltativo)</label>
            <input value={f.iban} onChange={e => setF({ ...f, iban: e.target.value.toUpperCase() })} className={inputCls} />
          </div>
        )}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Saldo iniziale (€)</label>
            <input inputMode="decimal" value={f.saldo} onChange={e => setF({ ...f, saldo: e.target.value })} className={inputCls} />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">alla data</label>
            <input type="date" value={f.dataSaldo} onChange={e => setF({ ...f, dataSaldo: e.target.value })} className={inputCls} />
          </div>
        </div>
        {conto && (
          <label className="flex items-center gap-2 text-sm text-gray-700">
            <input type="checkbox" checked={f.attivo} onChange={e => setF({ ...f, attivo: e.target.checked })} />
            Conto attivo (togli la spunta se il conto è stato chiuso)
          </label>
        )}
        <div className="flex gap-3 justify-end pt-1">
          <button onClick={onClose} className="px-4 py-2 border border-gray-200 rounded-lg text-sm hover:bg-gray-50">Annulla</button>
          <button onClick={() => salva.mutate()} disabled={!f.nome.trim() || salva.isPending}
            className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50">
            {salva.isPending ? 'Salvataggio…' : 'Salva'}
          </button>
        </div>
      </div>
    </div>
  )
}
