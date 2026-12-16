import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  headers: { 'Content-Type': 'application/json' },
})

// Request interceptor: attach JWT token if present
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('rechurch_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// Response interceptor: on 401 clear token and redirect to login
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (
      error.response?.status === 401 &&
      !error.config?.url?.includes('/auth/login')
    ) {
      localStorage.removeItem('rechurch_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

/**
 * Aggiunge il token di accesso a un link di download (PDF, backup, export).
 * Un normale <a href> o <iframe> non può inviare l'header Authorization, quindi
 * per le sole richieste GET il backend accetta anche ?token=.
 */
export function withToken(url: string): string {
  const token = localStorage.getItem('rechurch_token')
  if (!token) return url
  return `${url}${url.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}`
}

export interface Battesimo {
  id: number
  nome: string
  cognome: string
  data_nascita?: string
  luogo_nascita?: string
  data_battesimo: string
  luogo_battesimo: string
  chiesa_id?: number | null
  padre_nome?: string
  madre_nome?: string
  padrino_nome?: string
  madrina_nome?: string
  ministro: string
  numero_registro?: string
  anno_registro?: number
  note?: string
  created_at?: string
  updated_at?: string
}

export interface Cresima {
  id: number
  nome: string
  cognome: string
  data_nascita?: string
  luogo_nascita?: string
  data_cresima: string
  luogo_cresima: string
  chiesa_id?: number | null
  padre_nome?: string
  madre_nome?: string
  padrino_nome?: string
  madrina_nome?: string
  ministro: string
  vescovo?: string
  numero_registro?: string
  anno_registro?: number
  note?: string
  created_at?: string
  updated_at?: string
}

export interface Matrimonio {
  id: number
  sposo_nome: string
  sposo_cognome: string
  sposo_luogo_nascita?: string
  sposo_data_nascita?: string
  sposa_nome: string
  sposa_cognome: string
  sposa_luogo_nascita?: string
  sposa_data_nascita?: string
  data_matrimonio: string
  luogo_matrimonio: string
  chiesa_id?: number | null
  testimone1_nome?: string
  testimone2_nome?: string
  testimone3_nome?: string
  testimone4_nome?: string
  ministro: string
  numero_registro?: string
  anno_registro?: number
  note?: string
  created_at?: string
  updated_at?: string
}

export interface Comunione {
  id: number
  nome: string
  cognome: string
  data_nascita?: string
  luogo_nascita?: string
  data_comunione: string
  luogo_comunione?: string
  chiesa_id?: number | null
  padre_nome?: string
  madre_nome?: string
  ministro?: string
  numero_registro?: string
  anno_registro?: number
  note?: string
  created_at?: string
  updated_at?: string
}

export interface StatsPeriod {
  periodo: string
  battesimi: number
  cresime: number
  matrimoni: number
}

export interface Stats {
  battesimi: number
  cresime: number
  matrimoni: number
  per_anno: StatsPeriod[]
  per_mese: StatsPeriod[]
  per_decennio: StatsPeriod[]
}

export interface SacramentiParams {
  search?: string
  anno?: number
  chiesa_id?: number
  skip?: number
  limit?: number
}

/** Credito, debito o titolo del rendiconto diocesano */
export interface VoceFuoriCassa {
  descrizione: string
  importo: number | string
}

/** Dati del rendiconto diocesano, nell'anagrafica della parrocchia e di ogni chiesa */
export interface DatiDiocesani {
  codice_fiscale?: string | null
  cpae_data?: string | null
  cpae_verbale?: string | null
  crediti?: VoceFuoriCassa[] | null
  debiti?: VoceFuoriCassa[] | null
  titoli?: VoceFuoriCassa[] | null
}

export interface Chiesa extends DatiDiocesani {
  id: number
  nome: string
  indirizzo?: string | null
  cap?: string | null
  citta?: string | null
  provincia?: string | null
  telefono?: string | null
  email?: string | null
  rettore?: string | null
  principale: boolean
  attiva: boolean
  ordine: number
  note?: string | null
  battesimi?: number
  comunioni?: number
  cresime?: number
  matrimoni?: number
}

export type ChiesaInput = Omit<Chiesa, 'id' | 'battesimi' | 'comunioni' | 'cresime' | 'matrimoni'>

export const chieseApi = {
  list: (soloAttive = false) =>
    api.get<Chiesa[]>('/chiese/', { params: soloAttive ? { solo_attive: true } : undefined }).then(r => r.data),
  create: (data: Partial<ChiesaInput> & { nome: string }) =>
    api.post<Chiesa>('/chiese/', data).then(r => r.data),
  update: (id: number, data: Partial<ChiesaInput>) =>
    api.put<Chiesa>(`/chiese/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/chiese/${id}`),
  prossimoNumero: (tipo: string, anno: number, chiesa_id?: number | null) =>
    api.get<{ numero: number; anno: number }>('/chiese/prossimo-numero', {
      params: { tipo, anno, ...(chiesa_id ? { chiesa_id } : {}) },
    }).then(r => r.data.numero),
  assegnaSacramenti: (id: number, sovrascrivi = false) =>
    api.post<{ chiesa: string; battesimi: number; comunioni: number; cresime: number; matrimoni: number }>(
      `/chiese/${id}/assegna-sacramenti`, { sovrascrivi, aggiorna_luogo: true },
    ).then(r => r.data),
}

export const battesimiApi = {
  list: (params?: SacramentiParams) =>
    api.get<Battesimo[]>('/battesimi/', { params }).then(r => r.data),
  listWithTotal: (params?: SacramentiParams) =>
    api.get<Battesimo[]>('/battesimi/', { params }).then(r => ({
      data: r.data,
      total: parseInt(r.headers['x-total-count'] ?? '0', 10),
    })),
  get: (id: number) => api.get<Battesimo>(`/battesimi/${id}`).then(r => r.data),
  create: (data: Omit<Battesimo, 'id' | 'created_at' | 'updated_at'>) =>
    api.post<Battesimo>('/battesimi/', data).then(r => r.data),
  update: (id: number, data: Partial<Battesimo>) =>
    api.put<Battesimo>(`/battesimi/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/battesimi/${id}`),
}

export const cresimeApi = {
  list: (params?: SacramentiParams) =>
    api.get<Cresima[]>('/cresime/', { params }).then(r => r.data),
  listWithTotal: (params?: SacramentiParams) =>
    api.get<Cresima[]>('/cresime/', { params }).then(r => ({
      data: r.data,
      total: parseInt(r.headers['x-total-count'] ?? '0', 10),
    })),
  get: (id: number) => api.get<Cresima>(`/cresime/${id}`).then(r => r.data),
  create: (data: Omit<Cresima, 'id' | 'created_at' | 'updated_at'>) =>
    api.post<Cresima>('/cresime/', data).then(r => r.data),
  update: (id: number, data: Partial<Cresima>) =>
    api.put<Cresima>(`/cresime/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/cresime/${id}`),
}

export const matrimoniApi = {
  list: (params?: SacramentiParams) =>
    api.get<Matrimonio[]>('/matrimoni/', { params }).then(r => r.data),
  listWithTotal: (params?: SacramentiParams) =>
    api.get<Matrimonio[]>('/matrimoni/', { params }).then(r => ({
      data: r.data,
      total: parseInt(r.headers['x-total-count'] ?? '0', 10),
    })),
  get: (id: number) => api.get<Matrimonio>(`/matrimoni/${id}`).then(r => r.data),
  create: (data: Omit<Matrimonio, 'id' | 'created_at' | 'updated_at'>) =>
    api.post<Matrimonio>('/matrimoni/', data).then(r => r.data),
  update: (id: number, data: Partial<Matrimonio>) =>
    api.put<Matrimonio>(`/matrimoni/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/matrimoni/${id}`),
  anniversariProssimi: (giorni = 30) =>
    api.get<Anniversario[]>('/matrimoni/anniversari-prossimi/', { params: { giorni } }).then(r => r.data),
}

export const comunioniApi = {
  list: (params?: SacramentiParams) =>
    api.get<Comunione[]>('/comunioni/', { params }).then(r => r.data),
  listWithTotal: (params?: SacramentiParams) =>
    api.get<Comunione[]>('/comunioni/', { params }).then(r => ({
      data: r.data,
      total: parseInt(r.headers['x-total-count'] ?? '0', 10),
    })),
  get: (id: number) => api.get<Comunione>(`/comunioni/${id}`).then(r => r.data),
  create: (data: Omit<Comunione, 'id' | 'created_at' | 'updated_at'>) =>
    api.post<Comunione>('/comunioni/', data).then(r => r.data),
  update: (id: number, data: Partial<Comunione>) =>
    api.put<Comunione>(`/comunioni/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/comunioni/${id}`),
}

export interface AnniPresenti {
  battesimi: number[]
  comunioni: number[]
  cresime: number[]
  matrimoni: number[]
  eventi: number[]
}

export const statsApi = {
  get: (params?: { dal?: string; al?: string }) =>
    api.get<Stats>('/stats/', { params }).then(r => r.data),
  /** Anni in cui ci sono registrazioni, per i selettori d'anno */
  anni: () => api.get<AnniPresenti>('/stats/anni').then(r => r.data),
}

export interface ParrocchiaConfig extends DatiDiocesani {
  id: number
  nome: string
  diocesi?: string
  indirizzo?: string
  cap?: string
  citta?: string
  provincia?: string
  telefono?: string
  email?: string
  parroco?: string
  logo_path?: string
  updated_at?: string
}

export interface ModuloConfig {
  id: number
  codice: string
  nome: string
  descrizione?: string
  icona?: string
  attivo: boolean
  ordine: number
}

export interface SistemaStats {
  versione: string
  db_size_mb: number
  totale_utenti: number
  totale_battesimi: number
  totale_cresime: number
  totale_matrimoni: number
  totale_persone: number
  totale_movimenti: number
  ultimo_backup?: string
  db_tipo?: string
  db_host?: string
}

export interface ApplicaLuogoResult {
  valore: string
  battesimi: number
  comunioni: number
  cresime: number
  matrimoni: number
}

export type TipoVerifica = 'battesimi' | 'comunioni' | 'cresime' | 'matrimoni' | 'archivio'

export interface ProblemaVerifica {
  chiave: string
  tipo: TipoVerifica
  record_id: number | null
  persona: string
  categoria: string
  messaggio: string
  origine: 'controllo' | 'import' | 'manuale'
}

export const verificheApi = {
  lista: () =>
    api.get<{ totale: number; problemi: ProblemaVerifica[] }>('/verifiche/').then(r => r.data),
  conteggio: () => api.get<{ totale: number }>('/verifiche/conteggio').then(r => r.data),
  // "È corretto così" per un controllo, oppure segna risolta una segnalazione
  ignora: (chiave: string) => api.post('/verifiche/ignora', { chiave }).then(r => r.data),
}

export interface Compleanno {
  id: number
  nome: string
  cognome: string
  data_nascita: string
  giorni_mancanti: number
  eta: number
  data_compleanno: string
}

export interface Anniversario {
  id: number
  sposo: string
  sposa: string
  data_matrimonio: string
  giorni_mancanti: number
  anni: number
  data_anniversario: string
}

export const configApi = {
  get: () => api.get<ParrocchiaConfig>('/config/').then(r => r.data),
  update: (data: Partial<Omit<ParrocchiaConfig, 'id' | 'logo_path' | 'updated_at'>>) =>
    api.put<ParrocchiaConfig>('/config/', data).then(r => r.data),
  uploadLogo: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post<{ logo_url: string }>('/config/logo', fd,
      { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data)
  },
  deleteLogo: () => api.delete('/config/logo'),
  getModuli: () => api.get<ModuloConfig[]>('/config/moduli/').then(r => r.data),
  updateModulo: (codice: string, attivo: boolean) =>
    api.put<ModuloConfig>(`/config/moduli/${codice}`, { attivo }).then(r => r.data),
  getSistema: () => api.get<SistemaStats>('/config/sistema/').then(r => r.data),
  applicaLuogo: (valore?: string, sovrascrivi = true) =>
    api.post<ApplicaLuogoResult>('/config/applica-luogo', { valore, sovrascrivi }).then(r => r.data),
}

export const pdfApi = {
  // Download (Content-Disposition: attachment)
  battesimoUrl:  (id: number) => withToken(`/api/pdf/battesimo/${id}`),
  comunioneUrl:  (id: number) => withToken(`/api/pdf/comunione/${id}`),
  cresimaUrl:    (id: number) => withToken(`/api/pdf/cresima/${id}`),
  matrimonioUrl: (id: number) => withToken(`/api/pdf/matrimonio/${id}`),
  // Inline view (apre nel browser)
  battesimoView:  (id: number) => withToken(`/api/pdf/battesimo/${id}?inline=1`),
  comunioneView:  (id: number) => withToken(`/api/pdf/comunione/${id}?inline=1`),
  cresimaView:    (id: number) => withToken(`/api/pdf/cresima/${id}?inline=1`),
  matrimonioView: (id: number) => withToken(`/api/pdf/matrimonio/${id}?inline=1`),
  // Stampa elenco (lista filtrata)
  elencoView: (tipo: 'battesimi' | 'comunioni' | 'cresime' | 'matrimoni', params: Record<string, string | number | undefined>) => {
    const q = new URLSearchParams({ inline: '1' })
    Object.entries(params).forEach(([k, v]) => { if (v != null && v !== '') q.append(k, String(v)) })
    return withToken(`/api/pdf/elenco/${tipo}?${q.toString()}`)
  },
}

export interface ReportTemplate {
  tipo: string
  titolo?: string
  intro?: string
  body?: string
  chiusura?: string
  firma_label?: string
  updated_at?: string
}

export interface Placeholder {
  key: string
  label: string
}

export const reportTemplatesApi = {
  list: () => api.get<ReportTemplate[]>('/report-templates/').then(r => r.data),
  // Preview URL already carries a query string so callers can append `&_=<n>` cache-busters.
  previewUrl: (tipo: string) => withToken(`/api/pdf/preview/${tipo}?inline=true`),
  get: (tipo: string) => api.get<ReportTemplate>(`/report-templates/${tipo}`).then(r => r.data),
  update: (tipo: string, data: Partial<ReportTemplate>) =>
    api.put<ReportTemplate>(`/report-templates/${tipo}`, data).then(r => r.data),
  reset: (tipo: string) =>
    api.post<ReportTemplate>(`/report-templates/${tipo}/reset`).then(r => r.data),
  placeholders: (tipo: string) =>
    api.get<{ tipo: string; placeholders: Placeholder[] }>(`/report-templates/${tipo}/placeholders`).then(r => r.data),
}

export type TipoAnagrafica = 'categorie' | 'fornitori'

export interface EsitoImportAnagrafiche {
  tipo: TipoAnagrafica
  anteprima: boolean
  conteggio: { nuova: number; presente: number; errore: number }
  righe: { riga: number; valori: Record<string, string>; stato: 'nuova' | 'presente' | 'errore'; messaggio: string }[]
}

/** Import di categorie contabili e fornitori da Excel o CSV (con anteprima) */
export const importAnagraficheApi = {
  importa: (tipo: TipoAnagrafica, file: File, anteprima: boolean) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post<EsitoImportAnagrafiche>(`/contabilita/import/${tipo}`, fd, {
      params: { anteprima }, headers: { 'Content-Type': 'multipart/form-data' },
    }).then(r => r.data)
  },
  modelloUrl: (tipo: TipoAnagrafica) => withToken(`/api/contabilita/import/modello/${tipo}`),
}

export const importApi = {
  previewCsv: (tipo: string, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post<{ columns: string[]; preview: Record<string, string>[]; total_rows: number }>(
      `/import/csv/${tipo}/preview`,
      fd,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ).then(r => r.data)
  },
  importCsv: (tipo: string, file: File, mapping: Record<string, string>) => {
    const fd = new FormData()
    fd.append('file', file)
    fd.append('mapping', JSON.stringify(mapping))
    return api.post<{ inserted: number; errors: string[]; total_rows: number }>(
      `/import/csv/${tipo}`,
      fd,
      { headers: { 'Content-Type': 'multipart/form-data' } }
    ).then(r => r.data)
  },
  uploadMdb: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post<{
      session_id: string
      tables: { name: string; columns: string[]; sample: string[][] }[]
    }>('/import/mdb', fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(r => r.data)
  },
  confirmMdb: (payload: {
    session_id: string
    mappings: { table: string; tipo: string; column_mapping: Record<string, string> }[]
  }) =>
    api.post<{ inserted: number; errors: string[] }>('/import/mdb/confirm', payload).then(r => r.data),
}

export interface AuthUser {
  id: number
  nome: string
  cognome: string
  email: string
  ruolo: string
  attivo: boolean
  /** Se impostata (e il ruolo non è admin) l'utente vede solo questa chiesa */
  chiesa_id?: number | null
  ultimo_accesso?: string
  created_at?: string
  /** Password provvisoria: va cambiata prima di usare il programma */
  deve_cambiare_password?: boolean
}

export const authApi = {
  login: (email: string, password: string) =>
    api.post<{ access_token: string; token_type: string; user: AuthUser }>(
      '/auth/login',
      { email, password }
    ).then(r => r.data),
  me: () => api.get<AuthUser>('/auth/me').then(r => r.data),
  cambiaPassword: (password_attuale: string, nuova_password: string) =>
    api.put<{ ok: boolean; message: string; access_token: string }>(
      '/auth/cambia-password', { password_attuale, nuova_password }).then(r => r.data),
  /** Solo amministratori: genera una password provvisoria per un altro utente */
  resetPassword: (id: number) =>
    api.post<{ password_temporanea: string }>(`/auth/utenti/${id}/reset-password`).then(r => r.data),
  listUtenti: () => api.get<AuthUser[]>('/auth/utenti').then(r => r.data),
  createUtente: (data: {
    nome: string; cognome: string; email: string; ruolo: string; password: string; chiesa_id?: number | null
  }) => api.post<AuthUser>('/auth/utenti', data).then(r => r.data),
  updateUtente: (id: number, data: Partial<{
    nome: string; cognome: string; email: string; ruolo: string; attivo: boolean; chiesa_id: number | null
  }>) => api.put<AuthUser>(`/auth/utenti/${id}`, data).then(r => r.data),
  deleteUtente: (id: number) => api.delete(`/auth/utenti/${id}`).then(r => r.data),
}

export const backupApi = {
  esegui: () => api.post<{ filename: string; size_kb: number }>('/backup/esegui').then(r => r.data),
  lista: () => api.get<{ filename: string; size_kb: number; created_at: string }[]>('/backup/lista').then(r => r.data),
  downloadUrl: (filename: string) => withToken(`/api/backup/${filename}`),
}

export interface Famiglia {
  id: number
  cognome: string
  indirizzo?: string
  cap?: string
  citta?: string
  telefono?: string
  note?: string
  num_persone?: number
  created_at?: string
  updated_at?: string
}

export interface Persona {
  id: number
  nome: string
  cognome: string
  sesso?: string
  data_nascita?: string
  luogo_nascita?: string
  indirizzo?: string
  cap?: string
  citta?: string
  telefono?: string
  email?: string
  famiglia_id?: number
  famiglia_cognome?: string
  note?: string
  created_at?: string
  updated_at?: string
  // from PersonaDetail
  battesimo?: Battesimo
  cresima?: Cresima
  matrimonio?: Matrimonio
  ruolo_matrimonio?: string
}

export const rubricaApi = {
  listPersone: (params?: { search?: string; famiglia_id?: number; skip?: number; limit?: number }) =>
    api.get<Persona[]>('/rubrica/persone/', { params }).then(r => r.data),
  getPersona: (id: number) => api.get<Persona>(`/rubrica/persone/${id}`).then(r => r.data),
  createPersona: (data: Omit<Persona, 'id' | 'created_at' | 'updated_at' | 'famiglia_cognome' | 'battesimo' | 'cresima' | 'matrimonio' | 'ruolo_matrimonio'>) =>
    api.post<Persona>('/rubrica/persone/', data).then(r => r.data),
  updatePersona: (id: number, data: Partial<Omit<Persona, 'famiglia_id'>> & { famiglia_id?: number | null }) =>
    api.put<Persona>(`/rubrica/persone/${id}`, data).then(r => r.data),
  deletePersona: (id: number) => api.delete(`/rubrica/persone/${id}`),
  linkSacramento: (personaId: number, tipo: string, sacramento_id: number, ruolo?: string) =>
    api.post(`/rubrica/persone/${personaId}/sacramento`, { tipo, sacramento_id, ruolo }).then(r => r.data),
  unlinkSacramento: (personaId: number, tipo: string) =>
    api.delete(`/rubrica/persone/${personaId}/sacramento/${tipo}`).then(r => r.data),

  listFamiglie: (params?: { search?: string; skip?: number; limit?: number }) =>
    api.get<Famiglia[]>('/rubrica/famiglie/', { params }).then(r => r.data),
  getFamiglia: (id: number) => api.get<Famiglia & { persone: Persona[] }>(`/rubrica/famiglie/${id}`).then(r => r.data),
  createFamiglia: (data: Omit<Famiglia, 'id' | 'created_at' | 'updated_at' | 'num_persone'>) =>
    api.post<Famiglia>('/rubrica/famiglie/', data).then(r => r.data),
  updateFamiglia: (id: number, data: Partial<Famiglia>) =>
    api.put<Famiglia>(`/rubrica/famiglie/${id}`, data).then(r => r.data),
  deleteFamiglia: (id: number) => api.delete(`/rubrica/famiglie/${id}`),
  complegenniProssimi: (giorni = 30) =>
    api.get<Compleanno[]>('/rubrica/persone/compleanni-prossimi/', { params: { giorni } }).then(r => r.data),
}

export interface CategoriaContabile {
  id: number
  nome: string
  tipo: 'entrata' | 'uscita'
  colore?: string
  note?: string
  voce_rendiconto?: string | null
  created_at?: string
}

/** Voce del rendiconto diocesano (E1…E17, U18…U42) */
export interface VoceRendiconto {
  codice: string
  tipo: 'entrata' | 'uscita'
  numero: string
  testo: string
  nome: string
  sezione: 'ord' | 'giro'
}

export interface Fornitore {
  id: number
  nome: string
  partita_iva?: string
  indirizzo?: string
  telefono?: string
  email?: string
  note?: string
  created_at?: string
}

export interface MovimentoContabile {
  id: number
  data: string
  tipo: 'entrata' | 'uscita'
  importo: number
  descrizione: string
  categoria_id?: number
  categoria_nome?: string
  fornitore_id?: number
  fornitore_nome?: string
  /** null = cassa della parrocchia */
  chiesa_id?: number | null
  chiesa_nome?: string
  /** Conto (contanti o banca) del movimento: determina la cassa */
  conto_id?: number | null
  conto_nome?: string
  /** true se il movimento è in un anno contabile chiuso (non modificabile) */
  anno_chiuso?: boolean
  numero_documento?: string
  metodo_pagamento?: string
  note?: string
  allegato_path?: string
  allegato_nome?: string
  created_at?: string
  updated_at?: string
}

export interface RiepilogoCassa {
  chiesa_id: number | null
  cassa: string
  entrate: number
  uscite: number
  saldo: number
}

export interface RiepilogoContabile {
  per_cassa: RiepilogoCassa[]
  totale_entrate: number
  totale_uscite: number
  saldo: number
  per_categoria: { categoria_id: number | null; categoria: string; tipo: string; colore: string; totale: number }[]
}

export const contabilitaApi = {
  vociRendiconto: () =>
    api.get<VoceRendiconto[]>('/contabilita/voci-rendiconto/').then(r => r.data),
  creaCategorieDiocesane: () =>
    api.post<{ create: number; collegate: number }>('/contabilita/categorie/modello-diocesano').then(r => r.data),
  listCategorie: (tipo?: string) =>
    api.get<CategoriaContabile[]>('/contabilita/categorie/', { params: tipo ? { tipo } : {} }).then(r => r.data),
  createCategoria: (data: Omit<CategoriaContabile, 'id' | 'created_at'>) =>
    api.post<CategoriaContabile>('/contabilita/categorie/', data).then(r => r.data),
  updateCategoria: (id: number, data: Partial<CategoriaContabile>) =>
    api.put<CategoriaContabile>(`/contabilita/categorie/${id}`, data).then(r => r.data),
  deleteCategoria: (id: number) => api.delete(`/contabilita/categorie/${id}`),

  listFornitori: (search?: string) =>
    api.get<Fornitore[]>('/contabilita/fornitori/', { params: search ? { search } : {} }).then(r => r.data),
  createFornitore: (data: Omit<Fornitore, 'id' | 'created_at'>) =>
    api.post<Fornitore>('/contabilita/fornitori/', data).then(r => r.data),
  updateFornitore: (id: number, data: Partial<Fornitore>) =>
    api.put<Fornitore>(`/contabilita/fornitori/${id}`, data).then(r => r.data),
  deleteFornitore: (id: number) => api.delete(`/contabilita/fornitori/${id}`),

  listMovimenti: (params?: {
    search?: string; tipo?: string; categoria_id?: number; fornitore_id?: number;
    cassa?: string; conto_id?: number; anno?: number; dal?: string; al?: string; skip?: number; limit?: number
  }) =>
    api.get<MovimentoContabile[]>('/contabilita/movimenti/', { params }).then(r => r.data),
  getMovimento: (id: number) => api.get<MovimentoContabile>(`/contabilita/movimenti/${id}`).then(r => r.data),
  createMovimento: (data: Omit<MovimentoContabile, 'id' | 'created_at' | 'updated_at' | 'categoria_nome' | 'fornitore_nome' | 'chiesa_nome' | 'conto_nome' | 'anno_chiuso'>) =>
    api.post<MovimentoContabile>('/contabilita/movimenti/', data).then(r => r.data),
  updateMovimento: (id: number, data: Partial<MovimentoContabile>) =>
    api.put<MovimentoContabile>(`/contabilita/movimenti/${id}`, data).then(r => r.data),
  deleteMovimento: (id: number) => api.delete(`/contabilita/movimenti/${id}`),

  uploadAllegato: (id: number, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post<MovimentoContabile>(`/contabilita/movimenti/${id}/allegato`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }).then(r => r.data)
  },
  getAllegatoUrl: (id: number) => `${api.defaults.baseURL}/contabilita/movimenti/${id}/allegato`,
  // Scarica l'allegato via axios (col token JWT) come blob — un <a href> semplice
  // non invierebbe l'header di autenticazione e verrebbe rifiutato (401).
  downloadAllegato: (id: number) =>
    api.get(`/contabilita/movimenti/${id}/allegato`, { responseType: 'blob' }).then(r => r.data as Blob),
  deleteAllegato: (id: number) => api.delete(`/contabilita/movimenti/${id}/allegato`),

  riepilogo: (params?: { dal?: string; al?: string; cassa?: string; anno?: number }) =>
    api.get<RiepilogoContabile>('/contabilita/riepilogo/', { params }).then(r => r.data),

  exportExcelUrl: (dal?: string, al?: string, cassa?: string, anno?: number) => {
    const p = new URLSearchParams()
    if (anno) p.set('anno', String(anno))
    if (dal) p.set('dal', dal)
    if (al) p.set('al', al)
    if (cassa) p.set('cassa', cassa)
    return withToken(`/api/contabilita/export/excel${p.toString() ? '?' + p.toString() : ''}`)
  },
}

export type TipoConto = 'contanti' | 'banca' | 'postale' | 'altro'

export interface ContoFinanziario {
  id: number
  nome: string
  tipo: TipoConto
  /** null = conto della parrocchia */
  chiesa_id: number | null
  iban?: string | null
  saldo_iniziale: number | string
  data_saldo_iniziale?: string | null
  attivo: boolean
  ordine: number
  note?: string | null
  cassa: string
  saldo_attuale: number | string
  movimenti: number
}

export type ContoInput = Partial<Omit<ContoFinanziario, 'id' | 'cassa' | 'saldo_attuale' | 'movimenti'>> & { nome: string }

export interface ContoDestinazione {
  id: number
  nome: string
  tipo: TipoConto
  chiesa_id: number | null
  cassa: string
}

export interface Giroconto {
  id: number
  data: string
  importo: number | string
  conto_da_id: number
  conto_a_id: number
  conto_da_nome?: string
  conto_a_nome?: string
  descrizione?: string | null
  note?: string | null
  anno_chiuso?: boolean
}

export type GirocontoInput = Omit<Giroconto, 'id' | 'conto_da_nome' | 'conto_a_nome' | 'anno_chiuso'>

export interface AnnoContabile {
  anno: number
  chiuso: boolean
  chiuso_il?: string | null
  chiuso_da?: string | null
}

type Importo = number | string

export interface VociSituazione {
  riporto: Importo
  apertura: Importo
  entrate: Importo
  uscite: Importo
  giro_in: Importo
  giro_out: Importo
  saldo_finale: Importo
}

export interface SituazioneConto extends VociSituazione {
  conto_id: number
  nome: string
  tipo: TipoConto
  attivo: boolean
}

export interface SituazioneCassa extends VociSituazione {
  chiesa_id: number | null
  cassa: string
  conti: SituazioneConto[]
}

export interface SaldoMese {
  mese: number
  riporto: number | string
  apertura: number | string
  entrate: number | string
  uscite: number | string
  giro_in: number | string
  giro_out: number | string
  saldo_finale: number | string
}

export interface SituazioneAnno {
  anno: number
  mese?: number | null
  chiuso: boolean
  chiuso_il?: string | null
  chiuso_da?: string | null
  casse: SituazioneCassa[]
  totali: VociSituazione
}

export const contiApi = {
  list: (cassa?: string) =>
    api.get<ContoFinanziario[]>('/contabilita/conti/', { params: cassa ? { cassa } : {} }).then(r => r.data),
  destinazioni: () => api.get<ContoDestinazione[]>('/contabilita/conti/destinazioni').then(r => r.data),
  create: (data: ContoInput) => api.post<ContoFinanziario>('/contabilita/conti/', data).then(r => r.data),
  update: (id: number, data: Partial<ContoInput>) =>
    api.put<ContoFinanziario>(`/contabilita/conti/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/contabilita/conti/${id}`),

  listGiroconti: (params?: { anno?: number; conto_id?: number; cassa?: string }) =>
    api.get<Giroconto[]>('/contabilita/giroconti/', { params }).then(r => r.data),
  createGiroconto: (data: GirocontoInput) =>
    api.post<Giroconto>('/contabilita/giroconti/', data).then(r => r.data),
  updateGiroconto: (id: number, data: Partial<GirocontoInput>) =>
    api.put<Giroconto>(`/contabilita/giroconti/${id}`, data).then(r => r.data),
  deleteGiroconto: (id: number) => api.delete(`/contabilita/giroconti/${id}`),

  anni: () =>
    api.get<{ corrente: number; anni: AnnoContabile[] }>('/contabilita/anni/').then(r => r.data),
  situazione: (anno: number, cassa?: string, mese?: number) =>
    api.get<SituazioneAnno>('/contabilita/situazione/', {
      params: { anno, ...(cassa ? { cassa } : {}), ...(mese ? { mese } : {}) },
    }).then(r => r.data),
  mesi: (anno: number, cassa?: string) =>
    api.get<{ anno: number; mesi: SaldoMese[] }>('/contabilita/mesi/', { params: { anno, ...(cassa ? { cassa } : {}) } }).then(r => r.data),
  meseUrl: (anno: number, mese: number, cassa?: string) =>
    withToken(`/api/pdf/contabilita-mese?anno=${anno}&mese=${mese}${cassa ? `&cassa=${encodeURIComponent(cassa)}` : ''}`),
  chiudiAnno: (anno: number) => api.post(`/contabilita/anni/${anno}/chiudi`).then(r => r.data),
  riapriAnno: (anno: number) => api.post(`/contabilita/anni/${anno}/riapri`).then(r => r.data),
  rendicontoUrl: (anno: number, cassa?: string) =>
    withToken(`/api/pdf/rendiconto?anno=${anno}${cassa ? `&cassa=${encodeURIComponent(cassa)}` : ''}`),
}

export interface CategoriaEvento {
  id: number
  nome: string
  colore: string
}

export interface Evento {
  id: number
  titolo: string
  descrizione?: string
  data_inizio: string  // ISO datetime
  data_fine?: string
  tutto_il_giorno: boolean
  luogo?: string
  categoria_id?: number
  categoria_nome?: string
  categoria_colore?: string
  chiesa_id?: number | null
  chiesa_nome?: string
  ricorrenza?: string
  ricorrenza_fine?: string
  occurrence_start?: string
  occurrence_end?: string
  note?: string
  created_at?: string
  updated_at?: string
}

export const scadenziarioApi = {
  listCategorie: () => api.get<CategoriaEvento[]>('/scadenziario/categorie/').then(r => r.data),
  createCategoria: (data: Omit<CategoriaEvento, 'id'>) =>
    api.post<CategoriaEvento>('/scadenziario/categorie/', data).then(r => r.data),
  updateCategoria: (id: number, data: Partial<CategoriaEvento>) =>
    api.put<CategoriaEvento>(`/scadenziario/categorie/${id}`, data).then(r => r.data),
  deleteCategoria: (id: number) => api.delete(`/scadenziario/categorie/${id}`),

  listEventi: (params?: { dal?: string; al?: string; categoria_id?: number; chiesa_id?: number }) =>
    api.get<Evento[]>('/scadenziario/eventi/', { params }).then(r => r.data),
  getEvento: (id: number) => api.get<Evento>(`/scadenziario/eventi/${id}`).then(r => r.data),
  createEvento: (data: Omit<Evento, 'id' | 'created_at' | 'updated_at' | 'categoria_nome' | 'categoria_colore' | 'chiesa_nome' | 'occurrence_start' | 'occurrence_end'>) =>
    api.post<Evento>('/scadenziario/eventi/', data).then(r => r.data),
  updateEvento: (id: number, data: Partial<Evento>) =>
    api.put<Evento>(`/scadenziario/eventi/${id}`, data).then(r => r.data),
  deleteEvento: (id: number) => api.delete(`/scadenziario/eventi/${id}`),
  prossimiEventi: (giorni?: number) =>
    api.get<Evento[]>('/scadenziario/prossimi/', { params: giorni ? { giorni } : {} }).then(r => r.data),
}

export const dashboardApi = {
  /** Con `anno` i contatori dei sacramenti sono quelli di quell'anno */
  summary: (anno?: number) => api.get<{
    sacramenti: { battesimi: number; cresime: number; matrimoni: number }
    persone: number
    contabilita_mese: { mese: string; entrate: number; uscite: number; saldo: number }
  }>('/stats/dashboard/', { params: anno ? { anno } : {} }).then(r => r.data),
}

export default api
