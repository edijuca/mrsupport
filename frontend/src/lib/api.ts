const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1'
const TOKEN_KEY = 'mrsupport_token'
const METODOS_COM_CSRF = new Set(['POST', 'PATCH', 'PUT', 'DELETE'])

/** Guarda contra recursão ao verificar a sessão (/auth/me) a partir de um 401. */
let verificandoSessao = false

export type Perfil = 'admin' | 'tecnico' | 'visualizador'
export type StatusComputador = 'online' | 'offline' | 'atencao' | 'critico'
export type Severidade = 'info' | 'atencao' | 'critico'
export type StatusAlerta = 'aberto' | 'em_analise' | 'resolvido' | 'ignorado'
export type NivelEvento = 'critical' | 'error' | 'warning' | 'info'
export type Metrica = 'cpu' | 'ram' | 'disco' | 'alertas' | 'computadores'

export type Registro = Record<string, unknown>
export type Parametros = Record<string, string | number | boolean | null | undefined>

export interface Paginado<T> {
  itens: T[]
  total: number
  pagina: number
  por_pagina: number
  paginas: number
}

export interface Usuario {
  id: number
  nome: string
  login: string
  email?: string | null
  perfil: Perfil
  ativo?: boolean
  ultimo_acesso?: string | null
  criado_em?: string | null
}

export interface LoginResponse {
  access_token: string
  token_type: string
  expires_in: number
  usuario: Usuario
}

export interface Cliente {
  id: number
  nome: string
  descricao?: string | null
  ativo?: boolean
  computadores?: number
  criado_em?: string | null
}

export interface Computador {
  id: number
  hostname: string
  nome_amigavel?: string | null
  cliente_id?: number | null
  cliente?: string | null
  cliente_nome?: string | null
  fabricante?: string | null
  modelo?: string | null
  serial?: string | null
  sistema_operacional?: string | null
  versao?: string | null
  build?: string | null
  arquitetura?: string | null
  dominio?: string | null
  usuario_execucao?: string | null
  cpu_modelo?: string | null
  cpu_nucleos?: number | null
  cpu_threads?: number | null
  memoria_total_bytes?: number | null
  ultimo_ip?: string | null
  mac_address?: string | null
  status: StatusComputador
  ultima_comunicacao?: string | null
  primeiro_registro?: string | null
  agente_instalado?: boolean
  versao_agente?: string | null
  localizacao?: string | null
  observacoes?: string | null
  alertas_ativos?: number
  alertas_criticos?: number
  total_coletas?: number
  ultima_inicializacao?: string | null
  ultima_coleta?: Coleta | null
}

export interface Processo {
  id?: number
  nome: string
  pid?: number
  memoria_bytes?: number | null
  cpu_percent?: number | null
  coletado_em?: string | null
}

export interface ServicoWindows {
  id?: number
  nome: string
  nome_amigavel?: string | null
  estado?: string | null
  tipo_inicializacao?: string | null
  critico?: boolean
}

export interface Volume {
  unidade?: string
  nome_volume?: string
  sistema_arquivos?: string
  capacidade_bytes?: number
  espaco_livre_bytes?: number
  percentual_livre?: number
}

export interface InterfaceRede {
  nome?: string
  status?: string
  velocidade_mbps?: number
}

export interface ConfigRede {
  ip?: string
  mac?: string
  gateway?: string
  dhcp?: boolean
  dns?: string[]
  interfaces?: InterfaceRede[]
}

export interface Temporario {
  caminho?: string
  quantidade_arquivos?: number
  bytes?: number
}

export interface Defender {
  antivirus_enabled?: boolean
  real_time_enabled?: boolean
  assinaturas_atualizadas?: boolean
  ultima_atualizacao_assinaturas?: string | null
}

export interface Atualizacao {
  titulo?: string
  kb?: string
  instalada_em?: string | null
}

export interface Coleta {
  id: number
  coletado_em?: string | null
  recebido_em?: string | null
  agente?: string | null
  origem?: string | null
  cpu_percent?: number | null
  memoria_percent?: number | null
  memoria_total_bytes?: number | null
  memoria_utilizada_bytes?: number | null
  memoria_livre_bytes?: number | null
  uptime_segundos?: number | null
  disco_livre_percent?: number | null
  volumes?: Volume[]
  discos?: Registro[]
  rede?: ConfigRede
  processos?: Processo[]
  servicos?: ServicoWindows[]
  temporarios?: Temporario[]
  defender?: Defender
  atualizacoes?: Atualizacao[]
  dados_adicionais?: Registro
}

export interface Alerta {
  id: number
  computador_id: number
  hostname?: string | null
  codigo?: string | null
  categoria?: string | null
  severidade: Severidade
  titulo?: string | null
  descricao?: string | null
  evidencias?: unknown
  causa_provavel?: string | null
  recomendacao?: string | null
  origem?: string | null
  status: StatusAlerta
  ocorrencias?: number
  responsavel?: string | null
  criado_em?: string | null
  atualizado_em?: string | null
  resolvido_em?: string | null
}

export interface EventoWindows {
  id: number
  log?: string | null
  origem?: string | null
  event_id?: number | null
  nivel?: NivelEvento | null
  mensagem?: string | null
  event_record_id?: number | null
  ocorrencias?: number
  primeira_ocorrencia?: string | null
  ultima_ocorrencia?: string | null
}

export interface PontoMetrica {
  coletado_em?: string | null
  cpu_percent?: number | null
  ram_percent?: number | null
  disco_livre_min_percent?: number | null
}

export interface PontoSerie {
  rotulo: string
  valor: number
}

export interface SerieTemporal {
  metrica: Metrica
  unidade: string
  horas: number
  pontos: PontoSerie[]
}

export interface OcorrenciaDashboard {
  id: number
  computador_id?: number | null
  hostname?: string | null
  titulo?: string | null
  codigo?: string | null
  severidade?: Severidade | null
  status?: StatusAlerta | null
  criado_em?: string | null
}

export interface ResumoDashboard {
  total_computadores: number
  online: number
  offline: number
  atencao: number
  critico: number
  alertas_abertos: number
  alertas_criticos: number
  cpu_media?: number | null
  ram_media?: number | null
  discos_criticos: number
  ultimas_ocorrencias: OcorrenciaDashboard[]
}

export interface ResumoAlertas {
  por_status: Record<string, number>
  por_severidade: Record<string, number>
  abertos: number
  criticos: number
}

export interface Contagem {
  nome: string
  total: number
}

export interface InventarioResumo {
  total_computadores: number
  por_fabricante: Contagem[]
  por_sistema_operacional: Contagem[]
  por_cliente: Contagem[]
  sem_cliente: number
}

export interface ConfigResponse {
  valores: Record<string, unknown>
  somente_leitura: string[]
  descricoes: Record<string, string>
}

export interface RegraDiagnostico {
  codigo: string
  categoria?: string | null
  severidade?: Severidade | null
  titulo?: string | null
  descricao_template?: string | null
  causa_provavel?: string | null
  recomendacao?: string | null
  parametros?: Registro | null
  ativa?: boolean
}

export interface TokenInstalacao {
  id: number
  cliente_id?: number | null
  descricao?: string | null
  prefixo?: string | null
  token?: string
  aviso?: string
  criado_em?: string | null
  expira_em?: string | null
  usado_em?: string | null
  revogado_em?: string | null
  valido?: boolean
}

export interface Agente {
  id: number
  computador_id?: number | null
  token_prefixo?: string | null
  versao?: string | null
  criado_em?: string | null
  ultima_comunicacao?: string | null
  revogado_em?: string | null
  ativo?: boolean
}

export interface Auditoria {
  id: number
  acao: string
  usuario_id?: number | null
  alvo_tipo?: string | null
  alvo_id?: string | number | null
  detalhes?: unknown
  ip?: string | null
  criado_em?: string | null
}

export class ApiError extends Error {
  readonly status: number
  readonly statusText: string
  readonly body: unknown

  constructor(status: number, statusText: string, message: string, body: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.statusText = statusText
    this.body = body
  }
}

function valorComoTexto(valor: unknown): string {
  if (typeof valor === 'string') return valor
  if (typeof valor === 'number' || typeof valor === 'boolean') return String(valor)
  return ''
}

function mensagemDoCorpo(corpo: unknown, resposta: Response): string {
  if (corpo && typeof corpo === 'object') {
    const objeto = corpo as Record<string, unknown>
    const candidato = objeto.detail ?? objeto.mensagem ?? objeto.message ?? objeto.error
    const texto = valorComoTexto(candidato)
    if (texto) return texto
  }
  const textoDireto = valorComoTexto(corpo)
  if (textoDireto) return textoDireto
  return `Erro ${resposta.status} ${resposta.statusText}`.trim()
}

export function mensagemErro(erro: unknown): string {
  if (erro instanceof ApiError) return erro.message
  if (erro instanceof TypeError) return 'Não foi possível conectar ao servidor. Verifique sua conexão.'
  if (erro instanceof Error && erro.message) return erro.message
  return 'Ocorreu um erro inesperado. Tente novamente.'
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return window.localStorage.getItem(TOKEN_KEY)
}

export function setToken(token: string): void {
  if (typeof window !== 'undefined') window.localStorage.setItem(TOKEN_KEY, token)
}

export function removerToken(): void {
  if (typeof window !== 'undefined') window.localStorage.removeItem(TOKEN_KEY)
}

export function itensDe<T>(resposta: unknown): T[] {
  if (Array.isArray(resposta)) return resposta as T[]
  if (resposta && typeof resposta === 'object') {
    const objeto = resposta as Record<string, unknown>
    const itens = objeto.itens ?? objeto.data ?? objeto.resultados
    if (Array.isArray(itens)) return itens as T[]
  }
  return []
}

function queryString(parametros: Parametros = {}): string {
  const busca = new URLSearchParams()
  Object.entries(parametros).forEach(([chave, valor]) => {
    if (valor === undefined || valor === null || valor === '') return
    busca.set(chave, String(valor))
  })
  const resultado = busca.toString()
  return resultado ? `?${resultado}` : ''
}

interface OpcoesRequisicao {
  method?: string
  body?: unknown
  headers?: HeadersInit
}

function log(...args: unknown[]) {
  if (typeof window !== 'undefined') {
    console.log('[api]', new Date().toISOString(), ...args)
  }
}

async function request<T>(caminho: string, opcoes: OpcoesRequisicao = {}): Promise<T> {
  const metodo = (opcoes.method ?? 'GET').toUpperCase()
  const headers = new Headers(opcoes.headers)
  headers.set('Accept', 'application/json')

  const temCorpo = opcoes.body !== undefined
  if (temCorpo) headers.set('Content-Type', 'application/json')
  if (METODOS_COM_CSRF.has(metodo)) headers.set('X-MrSupport-CSRF', '1')

  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const init: RequestInit = {
    method: metodo,
    headers,
    credentials: 'include',
  }
  if (temCorpo) {
    init.body = typeof opcoes.body === 'string' ? opcoes.body : JSON.stringify(opcoes.body)
  }

  log('request:', metodo, caminho)

  let resposta: Response
  try {
    resposta = await fetch(`${BASE_URL}${caminho}`, init)
  } catch (erro) {
    log('request: erro de rede', erro)
    throw new TypeError(mensagemErro(erro))
  }

  log('response:', resposta.status, caminho)

  if (resposta.status === 401 && caminho !== '/auth/login') {
    log('response: 401 não autorizado, verificando sessão')
    // Não limpa o token aqui: um 401 transitório em uma requisição não pode
    // derrubar a sessão inteira. O AuthProvider verifica via /auth/me antes
    // de decidir se é preciso deslogar.
    if (!verificandoSessao && typeof window !== 'undefined') {
      window.dispatchEvent(new CustomEvent('mrsupport:unauthorized'))
    }
  }

  const textoBruto = await resposta.text()
  let corpo: unknown = null
  if (textoBruto) {
    try {
      corpo = JSON.parse(textoBruto) as unknown
    } catch {
      corpo = textoBruto
    }
  }

  if (!resposta.ok) {
    throw new ApiError(resposta.status, resposta.statusText, mensagemDoCorpo(corpo, resposta), corpo)
  }

  if (resposta.status === 204 || textoBruto === '') return undefined as T
  return corpo as T
}

/**
 * Verifica se a sessão ainda é válida chamando /auth/me.
 * Retorna o usuário se válido, null se o token expirou, ou undefined se
 * outra verificação já está em andamento (evita recursão e chamadas duplicadas).
 */
export async function verificarSessao(): Promise<Usuario | null | undefined> {
  if (verificandoSessao) return undefined
  verificandoSessao = true
  try {
    return await request<Usuario>('/auth/me')
  } catch {
    return null
  } finally {
    verificandoSessao = false
  }
}

export const api = {
  login: (dados: { login: string; senha: string }) =>
    request<LoginResponse>('/auth/login', { method: 'POST', body: dados }),
  logout: async () => {
    const resposta = await request<{ sucesso: boolean }>('/auth/logout', { method: 'POST' })
    removerToken()
    return resposta
  },
  me: () => request<Usuario>('/auth/me'),

  dashboardResumo: () => request<ResumoDashboard>('/dashboard/resumo'),
  dashboardSeries: (horas = 24, metrica: Metrica = 'cpu') =>
    request<SerieTemporal>(`/dashboard/series${queryString({ horas, metrica })}`),

  computadores: (parametros: Parametros = {}) =>
    request<Paginado<Computador>>(`/computadores${queryString(parametros)}`),
  computador: (id: number | string) => request<Computador>(`/computadores/${id}`),
  salvarComputador: (id: number | string, dados: Registro) =>
    request<Computador>(`/computadores/${id}`, { method: 'PATCH', body: dados }),
  metricasComputador: (id: number | string, horas = 24) =>
    request<{ pontos: PontoMetrica[]; horas: number }>(
      `/computadores/${id}/metricas${queryString({ horas })}`,
    ),
  coletasComputador: (id: number | string, parametros: Parametros = {}) =>
    request<Paginado<Coleta>>(`/computadores/${id}/coletas${queryString(parametros)}`),
  eventosComputador: (id: number | string, parametros: Parametros = {}) =>
    request<Paginado<EventoWindows>>(`/computadores/${id}/eventos${queryString(parametros)}`),
  processosComputador: (id: number | string) =>
    request<{ itens: Processo[]; total: number }>(`/computadores/${id}/processos`),
  servicosComputador: (id: number | string) =>
    request<{ itens: ServicoWindows[]; total: number }>(`/computadores/${id}/servicos`),
  alertasComputador: (id: number | string) =>
    request<{ itens: Alerta[]; total: number }>(`/computadores/${id}/alertas`),

  alertas: (parametros: Parametros = {}) =>
    request<Paginado<Alerta>>(`/alertas${queryString(parametros)}`),
  alertasResumo: () => request<ResumoAlertas>('/alertas/resumo'),
  alerta: (id: number | string) => request<Alerta>(`/alertas/${id}`),
  salvarAlerta: (id: number | string, dados: { status: StatusAlerta; responsavel?: string | null }) =>
    request<Alerta>(`/alertas/${id}`, { method: 'PATCH', body: dados }),

  inventarioResumo: () => request<InventarioResumo>('/inventario/resumo'),

  clientes: (incluirInativos = false) =>
    request<{ itens: Cliente[]; total: number }>(`/clientes${queryString({ incluir_inativos: incluirInativos })}`),
  cliente: (id: number | string) => request<Cliente>(`/clientes/${id}`),
  criarCliente: (dados: { nome: string; descricao?: string | null }) =>
    request<Cliente>('/clientes', { method: 'POST', body: dados }),
  salvarCliente: (id: number | string, dados: Registro) =>
    request<Cliente>(`/clientes/${id}`, { method: 'PATCH', body: dados }),
  inativarCliente: (id: number | string) =>
    request<void>(`/clientes/${id}`, { method: 'DELETE' }),

  configuracoes: () => request<ConfigResponse>('/configuracoes'),
  salvarConfiguracoes: (valores: Registro) =>
    request<{ alteradas: string[]; valores: Registro }>('/configuracoes', {
      method: 'PATCH',
      body: { valores },
    }),
  regras: () => request<{ itens: RegraDiagnostico[]; total: number }>('/configuracoes/regras'),
  salvarRegra: (codigo: string, dados: { ativa?: boolean; severidade?: Severidade; parametros?: Registro }) =>
    request<RegraDiagnostico>(`/configuracoes/regras/${encodeURIComponent(codigo)}`, {
      method: 'PATCH',
      body: dados,
    }),

  usuarios: () => request<{ itens: Usuario[]; total: number }>('/admin/usuarios'),
  criarUsuario: (dados: Registro) =>
    request<Usuario>('/admin/usuarios', { method: 'POST', body: dados }),
  salvarUsuario: (id: number | string, dados: Registro) =>
    request<Usuario>(`/admin/usuarios/${id}`, { method: 'PATCH', body: dados }),

  tokensInstalacao: () =>
    request<{ itens: TokenInstalacao[]; total: number }>('/admin/install-tokens'),
  criarTokenInstalacao: (dados: { cliente_id?: number | null; descricao?: string | null; validade_horas?: number }) =>
    request<TokenInstalacao>('/admin/install-tokens', { method: 'POST', body: dados }),
  revogarTokenInstalacao: (id: number | string) =>
    request<{ sucesso: boolean; revogado_em?: string | null }>(`/admin/install-tokens/${id}/revogar`, {
      method: 'POST',
    }),

  agentes: () => request<{ itens: Agente[]; total: number }>('/admin/agentes'),
  revogarAgente: (id: number | string) =>
    request<{ sucesso: boolean }>(`/admin/agentes/${id}/revogar`, { method: 'POST' }),

  auditoria: (parametros: Parametros = {}) =>
    request<Paginado<Auditoria>>(`/admin/auditoria${queryString(parametros)}`),
}