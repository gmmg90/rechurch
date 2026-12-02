import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router-dom'
import { Search, Plus, Pencil, Trash2, FileDown, Heart, Printer } from 'lucide-react'
import toast from 'react-hot-toast'
import { matrimoniApi, pdfApi, type Matrimonio } from '../../api/client'
import Pagination from '../../components/Pagination'
import { AnnoSelect, useAnniPresenti } from '../../components/SelettoreAnni'
import { CardList, CardItem, IconAction, Fab } from '../../components/Mobile'
import { numeroRegistro, formatDate } from '../../utils/date'
import { ChiesaFilter } from '../../components/ChiesaSelect'
import { TableSkeleton } from '../../components/LoadingSkeleton'

const PAGE_SIZE = 50

export default function MatrimoniList() {
  const [search, setSearch] = useState('')
  const [anno, setAnno] = useState('')
  const { data: anniPresenti } = useAnniPresenti()
  const [chiesa, setChiesa] = useState('')
  const [page, setPage] = useState(1)
  const navigate = useNavigate()
  const qc = useQueryClient()

  useEffect(() => { document.title = 'Matrimoni — ReChurch' }, [])
  useEffect(() => { setPage(1) }, [search, anno, chiesa])

  const { data: result, isLoading } = useQuery({
    queryKey: ['matrimoni', search, anno, chiesa, page],
    queryFn: () => matrimoniApi.listWithTotal({
      search: search || undefined,
      anno: anno ? Number(anno) : undefined,
      chiesa_id: chiesa ? Number(chiesa) : undefined,
      skip: (page - 1) * PAGE_SIZE,
      limit: PAGE_SIZE,
    }),
  })

  const data = result?.data ?? []
  const total = result?.total ?? 0

  const del = useMutation({
    mutationFn: (m: Matrimonio) => matrimoniApi.delete(m.id),
    onSuccess: (_data, m) => {
      qc.invalidateQueries({ queryKey: ['matrimoni'] })
      toast.success(`Matrimonio di ${m.sposo_cognome} e ${m.sposa_cognome} eliminato`)
    },
    onError: () => toast.error('Errore durante l\'eliminazione'),
  })

  const handleDelete = (m: Matrimonio) => {
    if (confirm(`Eliminare il matrimonio di ${m.sposo_cognome} e ${m.sposa_cognome}?`)) del.mutate(m)
  }

  const hasSearch = !!(search || anno || chiesa)

  return (
    <div className="p-4 sm:p-8">
      <Fab to="/matrimoni/nuovo" label="Nuovo" />
      <div className="flex items-center justify-between mb-4 md:mb-6">
        <div>
          <h1 className="hidden md:block text-2xl font-bold text-gray-800">Matrimoni</h1>
          <p className="text-gray-500 text-sm mt-0.5">{total} record trovati</p>
        </div>
        <Link
          to="/matrimoni/nuovo"
          className="hidden md:flex items-center gap-2 bg-indigo-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-indigo-700 transition-colors"
        >
          <Plus size={16} /> Nuovo
        </Link>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-gray-100">
        <div className="flex flex-wrap gap-3 p-4 border-b border-gray-100">
          <div className="relative flex-1 min-w-[12rem]">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={16} />
            <input
              className="w-full pl-9 pr-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-indigo-300"
              placeholder="Cerca per nome, ministro, luogo..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
          <AnnoSelect anni={anniPresenti?.matrimoni} value={anno} onChange={setAnno} className="w-full md:w-36" />
          <a
            href={pdfApi.elencoView('matrimoni', { search: search || undefined, anno: anno || undefined, chiesa_id: chiesa || undefined })}
            target="_blank"
            rel="noreferrer"
            className="hidden md:inline-flex items-center gap-1.5 px-3 py-2 border border-gray-200 rounded-lg text-sm text-gray-700 hover:bg-gray-50"
            title="Stampa l'elenco con i filtri attuali"
          >
            <Printer size={15} /> Stampa
          </a>
          <ChiesaFilter value={chiesa} onChange={setChiesa} />
        </div>

        {isLoading ? (
          <div className="p-4">
            <TableSkeleton rows={8} cols={7} />
          </div>
        ) : (<>
          <CardList>
            {data.length === 0 && (
              <li className="py-14 text-center text-gray-500">
                {hasSearch ? 'Nessun risultato con questi filtri' : <Link to="/matrimoni/nuovo" className="text-indigo-600 font-medium">Aggiungi il primo record</Link>}
              </li>
            )}
            {data.map(m => (
              <CardItem
                key={m.id}
                to={`/matrimoni/${m.id}/modifica`}
                title={`${m.sposo_nome} ${m.sposo_cognome}`}
                aside={formatDate(m.data_matrimonio)}
                subtitle={`e ${m.sposa_nome} ${m.sposa_cognome}` || undefined}
                meta={m.numero_registro ? `Reg. ${numeroRegistro(m)}` : undefined}
                actions={<>
                  <IconAction href={pdfApi.matrimonioUrl(m.id)} label="Scarica PDF" tone="green"><FileDown size={19} /></IconAction>
                  <IconAction onClick={() => handleDelete(m)} label="Elimina" tone="red"><Trash2 size={19} /></IconAction>
                </>}
              />
            ))}
          </CardList>
          <div className="hidden md:block overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-gray-500 border-b border-gray-100">
                  <th className="px-4 py-3 font-medium">Sposo</th>
                  <th className="px-4 py-3 font-medium">Sposa</th>
                  <th className="px-4 py-3 font-medium">Data</th>
                  <th className="px-4 py-3 font-medium">Luogo</th>
                  <th className="px-4 py-3 font-medium">Ministro</th>
                  <th className="px-4 py-3 font-medium">N. Registro</th>
                  <th className="px-4 py-3 font-medium w-24"></th>
                </tr>
              </thead>
              <tbody>
                {data.length === 0 ? (
                  <tr>
                    <td colSpan={7} className="text-center py-16">
                      <div className="flex flex-col items-center gap-3">
                        <div className="w-12 h-12 rounded-full bg-gray-100 flex items-center justify-center">
                          <Heart size={20} className="text-gray-400" />
                        </div>
                        <p className="text-gray-500 font-medium">Nessun risultato</p>
                        {hasSearch
                          ? <p className="text-gray-400 text-sm">Prova a modificare i filtri di ricerca</p>
                          : <Link to="/matrimoni/nuovo" className="text-indigo-600 text-sm hover:underline">Aggiungi il primo record</Link>
                        }
                      </div>
                    </td>
                  </tr>
                ) : (
                  data.map(m => (
                    <tr key={m.id} className="border-b border-gray-50 hover:bg-gray-50 transition-colors">
                      <td className="px-4 py-3 font-medium text-gray-800">{m.sposo_nome} {m.sposo_cognome}</td>
                      <td className="px-4 py-3 text-gray-700">{m.sposa_nome} {m.sposa_cognome}</td>
                      <td className="px-4 py-3 text-gray-600">{formatDate(m.data_matrimonio)}</td>
                      <td className="px-4 py-3 text-gray-600">{m.luogo_matrimonio}</td>
                      <td className="px-4 py-3 text-gray-600">{m.ministro}</td>
                      <td className="px-4 py-3 text-gray-500">{numeroRegistro(m)}</td>
                      <td className="px-4 py-3">
                        <div className="flex gap-2 justify-end">
                          <a
                            href={pdfApi.matrimonioUrl(m.id)}
                            target="_blank"
                            rel="noreferrer"
                            title="Scarica PDF"
                            className="p-1.5 text-gray-400 hover:text-green-600 hover:bg-green-50 rounded transition-colors"
                          >
                            <FileDown size={15} />
                          </a>
                          <button
                            onClick={() => navigate(`/matrimoni/${m.id}/modifica`)}
                            className="p-1.5 text-gray-400 hover:text-indigo-600 hover:bg-indigo-50 rounded transition-colors"
                          >
                            <Pencil size={15} />
                          </button>
                          <button
                            onClick={() => handleDelete(m)}
                            className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded transition-colors"
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>)}

        {!isLoading && total > PAGE_SIZE && (
          <div className="px-4 pb-4">
            <Pagination page={page} pageSize={PAGE_SIZE} total={total} onPage={setPage} />
          </div>
        )}
      </div>
    </div>
  )
}
