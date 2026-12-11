const FORMATADOR_NUMERO = new Intl.NumberFormat('pt-BR')
const FORMATADOR_DATA = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})
const FORMATADOR_DATA_CURTA = new Intl.DateTimeFormat('pt-BR', {
  day: '2-digit',
  month: '2-digit',
  year: 'numeric',
})

function numeroOuNulo(valor: unknown): number | null {
  if (typeof valor === 'number') return Number.isFinite(valor) ? valor : null
  if (typeof valor === 'string' && valor.trim() !== '') {
    const numero = Number(valor)
    return Number.isFinite(numero) ? numero : null
  }
  return null
}

function dataOuNula(valor: unknown): Date | null {
  if (valor instanceof Date) return Number.isNaN(valor.getTime()) ? null : valor
  if (typeof valor === 'number') {
    const data = new Date(valor)
    return Number.isNaN(data.getTime()) ? null : data
  }
  if (typeof valor === 'string' && valor.trim() !== '') {
    const data = new Date(valor)
    return Number.isNaN(data.getTime()) ? null : data
  }
  return null
}

export function texto(valor: unknown, vazio = '—'): string {
  if (typeof valor === 'string' && valor.trim() !== '') return valor
  if (typeof valor === 'number' && Number.isFinite(valor)) return String(valor)
  if (typeof valor === 'boolean') return valor ? 'Sim' : 'Não'
  return vazio
}

export function numero(valor: unknown, casasDecimais = 0): string {
  const numeroValor = numeroOuNulo(valor)
  if (numeroValor === null) return '—'
  return new Intl.NumberFormat('pt-BR', {
    minimumFractionDigits: casasDecimais,
    maximumFractionDigits: casasDecimais,
  }).format(numeroValor)
}

export function inteiro(valor: unknown): string {
  const numeroValor = numeroOuNulo(valor)
  return numeroValor === null ? '—' : FORMATADOR_NUMERO.format(Math.round(numeroValor))
}

export function porcentagem(valor: unknown, casasDecimais = 1): string {
  const numeroValor = numeroOuNulo(valor)
  return numeroValor === null ? '—' : `${numero(valor, casasDecimais)}%`
}

export function bytes(valor: unknown): string {
  const numeroValor = numeroOuNulo(valor)
  if (numeroValor === null) return '—'
  const unidades = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
  let indice = 0
  let resultado = numeroValor
  while (resultado >= 1024 && indice < unidades.length - 1) {
    resultado /= 1024
    indice += 1
  }
  const casas = indice === 0 ? 0 : resultado >= 100 ? 0 : 1
  return `${numero(resultado, casas)} ${unidades[indice]}`
}

export function dataHora(valor: unknown): string {
  const data = dataOuNula(valor)
  return data ? FORMATADOR_DATA.format(data) : '—'
}

export function dataCurta(valor: unknown): string {
  const data = dataOuNula(valor)
  return data ? FORMATADOR_DATA_CURTA.format(data) : '—'
}

export function relativo(valor: unknown): string {
  const data = dataOuNula(valor)
  if (!data) return '—'
  const minutos = Math.round((data.getTime() - Date.now()) / 60000)
  const absoluto = Math.abs(minutos)
  if (absoluto < 1) return 'agora'
  if (absoluto < 60) return `há ${absoluto} min`
  const horas = Math.round(absoluto / 60)
  if (horas < 24) return `há ${horas} h`
  const dias = Math.round(horas / 24)
  return `há ${dias} d`
}

export function duracao(segundos: unknown): string {
  const total = numeroOuNulo(segundos)
  if (total === null) return '—'
  const dias = Math.floor(total / 86400)
  const horas = Math.floor((total % 86400) / 3600)
  const minutos = Math.floor((total % 3600) / 60)
  const partes: string[] = []
  if (dias > 0) partes.push(`${dias} d`)
  if (horas > 0) partes.push(`${horas} h`)
  if (minutos > 0 || partes.length === 0) partes.push(`${minutos} min`)
  return partes.join(' ')
}

export function primeiroNome(nome: unknown): string {
  const textoNome = texto(nome, '')
  return textoNome ? textoNome.trim().split(/\s+/)[0] : 'usuário'
}

export const ROTULOS: Record<string, string> = {
  online: 'Online',
  offline: 'Offline',
  atencao: 'Atenção',
  critico: 'Crítico',
  aberto: 'Aberto',
  em_analise: 'Em análise',
  resolvido: 'Resolvido',
  ignorado: 'Ignorado',
  info: 'Informação',
  atencao_: 'Atenção',
  warning: 'Atenção',
  error: 'Erro',
  critical: 'Crítico',
  ativo: 'Ativo',
  inativo: 'Inativo',
  admin: 'Administrador',
  tecnico: 'Técnico',
  visualizador: 'Visualizador',
  true: 'Sim',
  false: 'Não',
}

export function rotulo(valor: unknown): string {
  const chave = texto(valor, '')
  return ROTULOS[chave] ?? chave.replaceAll('_', ' ')
}
