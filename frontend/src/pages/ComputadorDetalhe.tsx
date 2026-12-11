import { ArrowLeft, RefreshCw, Settings2 } from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PageHeader } from '@/components/ui/page-header'
import { Badge, StatusBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Pagination } from '@/components/ui/pagination'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { api, mensagemErro, type Alerta, type StatusAlerta, type StatusComputador, type Coleta } from '@/lib/api'
import { bytes, dataHora, duracao, inteiro, porcentagem, relativo, rotulo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'
import { cn } from '@/lib/utils'

interface FormularioComputador {
  nome_amigavel: string
  cliente_id: string
  localizacao: string
  observacoes: string
  status: StatusComputador
}

interface DiagnosticItem {
  codigo: string
  categoria: string
  severidade: string
  titulo: string
  descricao: string
  evidencias: unknown
  causa_provavel: string
  recomendacao: string
  status: string
  criado_em: string
}

interface IndicadorSaude {
  titulo: string
  porcentagem: number | null
  cor: string
  descricao?: string
}

const ABAS = [
  { valor: 'resumo', titulo: 'Resumo' },
  { valor: 'hardware', titulo: 'Hardware / SO' },
  { valor: 'discos', titulo: 'Discos e Volumes' },
  { valor: 'rede', titulo: 'Rede' },
  { valor: 'servicos', titulo: 'Serviços' },
  { valor: 'processos', titulo: 'Processos' },
  { valor: 'eventos', titulo: 'Eventos' },
  { valor: 'alertas', titulo: 'Alertas' },
  { valor: 'historico', titulo: 'Histórico / Coletas' },
  { valor: 'diagnostico', titulo: 'Diagnóstico e Saúde' },
]

function Campo({ titulo, valor, classe }: { titulo: string; valor: ReactNode; classe?: string }) {
  return (
    <div className={classe}>
      <dt className="text-xs text-muted-foreground">{titulo}</dt>
      <dd className="mt-0.5 truncate text-sm font-medium">{valor}</dd>
    </div>
  )
}

function Barra({ valor, cor }: { valor: number | null | undefined; cor: string }) {
  const numero = typeof valor === 'number' && Number.isFinite(valor) ? Math.max(0, Math.min(100, valor)) : 0
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-24 overflow-hidden rounded-full bg-muted">
        <div className={cn('h-full rounded-full', cor)} style={{ width: `${numero}%` }} />
      </div>
      <span className="text-xs tabular-nums">{porcentagem(valor)}</span>
    </div>
  )
}

function TituloSecao({ children }: { children: ReactNode }) {
  return <h3 className="mb-3 min-w-0 border-b border-border/60 pb-2 text-sm font-semibold">{children}</h3>
}

function rotuloDoPonto(dataIso?: string | null) {
  if (!dataIso) return '—'
  const data = new Date(dataIso)
  if (Number.isNaN(data.getTime())) return '—'
  return data.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
}

function alertaParaDiagnostico(a: Alerta): DiagnosticItem {
  return {
    codigo: a.codigo ?? `ALERT-${a.id}`,
    categoria: a.categoria ?? 'Sistema',
    severidade: a.severidade,
    titulo: a.titulo ?? a.codigo ?? `Alerta #${a.id}`,
    descricao: a.descricao ?? '',
    evidencias: a.evidencias ?? {},
    causa_provavel: a.causa_provavel ?? '',
    recomendacao: a.recomendacao ?? '',
    status: a.status,
    criado_em: a.criado_em ?? '',
  }
}

export function ComputadorDetalhe() {
  const parametros = useParams()
  const id = Number(parametros.id ?? 0)

  const [aba, setAba] = useState('resumo')
  const [horas, setHoras] = useState(24)
  const [coletasPagina, setColetasPagina] = useState(1)
  const [dialogoEdicao, setDialogoEdicao] = useState(false)
  const [salvando, setSalvando] = useState(false)
  const [erroAcao, setErroAcao] = useState<string | null>(null)
  const [formulario, setFormulario] = useState<FormularioComputador>({
    nome_amigavel: '',
    cliente_id: '',
    localizacao: '',
    observacoes: '',
    status: 'offline',
  })
  const [alertaSelecionado, setAlertaSelecionado] = useState<Alerta | null>(null)
  const [novoStatus, setNovoStatus] = useState<StatusAlerta>('em_analise')
  const [responsavel, setResponsavel] = useState('')
  const [severidadeFiltro, setSeveridadeFiltro] = useState<number | undefined>(undefined)
  const [categoriaFiltro, setCategoriaFiltro] = useState<string | undefined>(undefined)
  const [indicadores, setIndicadores] = useState<IndicadorSaude[]>([])

  const computador = useResource(() => api.computador(id), [id])
  const clientes = useResource(() => api.clientes(true).then((resposta) => resposta.itens), [])
  const metricas = useResource(() => api.metricasComputador(id, horas), [id, horas])
  const coletas = useResource(
    () => api.coletasComputador(id, { pagina: coletasPagina, por_pagina: 20 }),
    [id, coletasPagina],
  )
  const processos = useResource(() => api.processosComputador(id), [id])
  const servicos = useResource(() => api.servicosComputador(id), [id])
  const alertas = useResource(() => api.alertasComputador(id), [id])

  useEffect(() => {
    const dados = computador.data
    if (!dados) return
    setFormulario({
      nome_amigavel: dados.nome_amigavel ?? '',
      cliente_id: dados.cliente_id === null || dados.cliente_id === undefined ? '' : String(dados.cliente_id),
      localizacao: dados.localizacao ?? '',
      observacoes: dados.observacoes ?? '',
      status: dados.status,
    })
  }, [computador.data])

  const dados = computador.data
  const ultima = dados?.ultima_coleta ?? null
  const rede = ultima?.rede
  const volumes = ultima?.volumes ?? []
  const discos = ultima?.discos ?? []
  const temporarios = ultima?.temporarios ?? []
  const itensProcessos = processos.data?.itens ?? []
  const itensServicos = servicos.data?.itens ?? []
  const itensAlertas = alertas.data?.itens ?? []
  const itensColetas = (coletas.data as { itens?: Coleta[] } | undefined)?.itens ?? []
  const pontosGrafico = (metricas.data?.pontos ?? []).map((ponto) => ({
    ...ponto,
    rotulo: rotuloDoPonto(ponto.coletado_em),
  }))

  // Diagnósticos derivados dos alertas
  const itensDiagnosticos = itensAlertas.map(alertaParaDiagnostico)

  useEffect(() => {
    const itens = itensDiagnosticos
    const indicadoresCalculados: IndicadorSaude[] = []

    // CPU
    const ultimasColetas = itensColetas.slice(-3).filter((c) => c.cpu_percent !== null)
    const cpuPercent = ultimasColetas.length > 0
      ? ultimasColetas.reduce((sum, c) => sum + (c.cpu_percent ?? 0), 0) / ultimasColetas.length
      : null
    indicadoresCalculados.push({
      titulo: 'CPU',
      porcentagem: cpuPercent,
      cor: cpuPercent !== null && cpuPercent > 90 ? 'bg-red-500' : cpuPercent !== null && cpuPercent > 70 ? 'bg-amber-500' : 'bg-green-500'
    })

    // Memória
    const memoriaPercent = ultimasColetas.length > 0 ? ultimasColetas[0]?.memoria_percent ?? null : null
    indicadoresCalculados.push({
      titulo: 'Memória',
      porcentagem: memoriaPercent,
      cor: memoriaPercent !== null && memoriaPercent > 90 ? 'bg-red-500' : memoriaPercent !== null && memoriaPercent > 70 ? 'bg-amber-500' : 'bg-green-500'
    })

    // Disco
    const discoPercent = ultimasColetas.length > 0 ? 100 - (ultimasColetas[0]?.disco_livre_percent ?? 0) : null
    indicadoresCalculados.push({
      titulo: 'Disco',
      porcentagem: discoPercent,
      cor: discoPercent !== null && discoPercent < 10 ? 'bg-red-500' : discoPercent !== null && discoPercent < 20 ? 'bg-amber-500' : 'bg-green-500'
    })

    // Windows - eventos críticos
    const eventosCriticos = itens.filter((d) => d.severidade === 'critico' && d.categoria === 'Windows')
    indicadoresCalculados.push({
      titulo: 'Windows',
      porcentagem: eventosCriticos.length > 0 ? 100 : 0,
      cor: eventosCriticos.length > 0 ? 'bg-red-500' : 'bg-green-500',
      descricao: eventosCriticos.length > 0 ? `${eventosCriticos.length} eventos críticos` : 'Nenhum evento crítico'
    })

    // Aplicativos - regra APP_REPEATED_FAILURE
    const falhasAplicativos = itens.filter((d) => d.codigo === 'APP_REPEATED_FAILURE')
    indicadoresCalculados.push({
      titulo: 'Aplicativos',
      porcentagem: falhasAplicativos.length > 0 ? 100 : 0,
      cor: falhasAplicativos.length > 0 ? 'bg-red-500' : 'bg-green-500',
      descricao: falhasAplicativos.length > 0 ? `${falhasAplicativos.length} falhas recorrentes` : 'Nenhum problema'
    })

    // Comunicação
    const ultimaComunicacao = dados?.ultima_comunicacao ? new Date(dados.ultima_comunicacao) : null
    const horasDescompativacao = ultimaComunicacao ? Math.round((new Date().getTime() - ultimaComunicacao.getTime()) / 3600000) : null
    indicadoresCalculados.push({
      titulo: 'Comunicação',
      porcentagem: horasDescompativacao !== null ? Math.max(0, 100 - (horasDescompativacao / 10 * 10)) : 0,
      cor: horasDescompativacao !== null && horasDescompativacao > 10 * 60 ? 'bg-red-500' : horasDescompativacao !== null && horasDescompativacao > 2 ? 'bg-amber-500' : 'bg-green-500',
      descricao: horasDescompativacao !== null ? `${horasDescompativacao}h sem comunicação` : 'Comunicando normalmente'
    })

    setIndicadores(indicadoresCalculados)
  }, [itensDiagnosticos, itensColetas, dados])

  async function atualizarTudo() {
    await Promise.all([
      computador.recarregar(),
      metricas.recarregar(),
      coletas.recarregar(),
      processos.recarregar(),
      servicos.recarregar(),
      alertas.recarregar(),
    ])
  }

  async function salvarComputador() {
    setErroAcao(null)
    setSalvando(true)
    try {
      await api.salvarComputador(id, {
        nome_amigavel: formulario.nome_amigavel || null,
        cliente_id: formulario.cliente_id ? Number(formulario.cliente_id) : null,
        localizacao: formulario.localizacao || null,
        observacoes: formulario.observacoes || null,
        status: formulario.status,
      })
      setDialogoEdicao(false)
      await computador.recarregar()
    } catch (erro) {
      setErroAcao(mensagemErro(erro))
    } finally {
      setSalvando(false)
    }
  }

  async function salvarAlerta() {
    if (!alertaSelecionado) return
    setErroAcao(null)
    setSalvando(true)
    try {
      await api.salvarAlerta(alertaSelecionado.id, {
        status: novoStatus,
        responsavel: responsavel || null,
      })
      setAlertaSelecionado(null)
      await Promise.all([alertas.recarregar(), computador.recarregar()])
    } catch (erro) {
      setErroAcao(mensagemErro(erro))
    } finally {
      setSalvando(false)
    }
  }

  if (computador.loading && !dados) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-96 w-full" />
      </div>
    )
  }

  if (!dados && !computador.loading) {
    return (
      <div className="space-y-4">
        <PageHeader titulo="Detalhe do computador" />
        <Card>
          <CardContent className="pt-5">
            <EmptyState
              titulo="Computador não encontrado."
              descricao="Verifique o identificador ou volte para a lista de computadores."
              acao={<Button asChild><Link to="/computadores"><ArrowLeft /> Voltar</Link></Button>}
            />
          </CardContent>
        </Card>
      </div>
    )
  }

  if (!dados) return null

  // Diagnósticos filtrados para a tabela
  const diagnosticosFiltrados = itensDiagnosticos
    .filter((d) => {
      if (!severidadeFiltro) return true
      if (severidadeFiltro === 2) return d.severidade === 'critico'
      if (severidadeFiltro === 1) return d.severidade !== 'critico'
      if (severidadeFiltro === 0) return d.severidade !== 'critico'
      return true
    })
    .filter((d) => !categoriaFiltro || d.categoria === categoriaFiltro)
    .map((d, indice) => ({ ...d, key: indice }))

  return (
    <div className="space-y-6">
      <PageHeader
        titulo={`Computador #${dados.id} · ${texto(dados.sistema_operacional, 'SO não informado')}`}
        descricao={texto(dados.nome_amigavel, dados.hostname)}
        acoes={
          <>
            <Button variant="outline" size="sm" asChild>
              <Link to="/computadores"><ArrowLeft /> Voltar</Link>
            </Button>
            <Button variant="outline" size="sm" onClick={() => void atualizarTudo()}>
              <RefreshCw /> Atualizar
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setErroAcao(null)
                setDialogoEdicao(true)
              }}
            >
              <Settings2 /> Editar
            </Button>
          </>
        }
      />

      {erroAcao ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {erroAcao}
        </div>
      ) : null}

      <Card>
        <CardContent className="flex flex-wrap items-center gap-x-8 gap-y-3 p-4">
          <div>
            <p className="text-xs text-muted-foreground">Status</p>
            <StatusBadge status={dados.status} />
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Cliente</p>
            <p className="text-sm font-medium">{texto(dados.cliente ?? dados.cliente_nome)}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Hostname</p>
            <p className="text-sm font-medium">{texto(dados.hostname)}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Última comunicação</p>
            <p className="text-sm font-medium">{relativo(dados.ultima_comunicacao)}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Alertas ativos</p>
            <p className="text-sm font-medium">
              {inteiro(dados.alertas_ativos ?? 0)}
              {(dados.alertas_criticos ?? 0) > 0 ? (
                <Badge variant="destructive" className="ml-2">{inteiro(dados.alertas_criticos)} críticos</Badge>
              ) : null}
            </p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Coletas</p>
            <p className="text-sm font-medium">{inteiro(dados.total_coletas ?? 0)}</p>
          </div>
        </CardContent>
      </Card>

      <Tabs value={aba} onValueChange={setAba}>
        <TabsList>
          {ABAS.map((item) => (
            <TabsTrigger key={item.valor} value={item.valor}>{item.titulo}</TabsTrigger>
          ))}
        </TabsList>

        <TabsContent value="resumo" className="space-y-4">
          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Identificação</CardTitle></CardHeader>
              <CardContent>
                <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
                  <Campo titulo="Hostname" valor={texto(dados.hostname)} />
                  <Campo titulo="Serial" valor={texto(dados.serial)} />
                  <Campo titulo="Fabricante" valor={texto(dados.fabricante)} />
                  <Campo titulo="Modelo" valor={texto(dados.modelo)} />
                  <Campo titulo="Sistema operacional" valor={texto(dados.sistema_operacional)} />
                  <Campo titulo="Versão / build" valor={`${texto(dados.versao)} / ${texto(dados.build)}`} />
                  <Campo titulo="Domínio" valor={texto(dados.dominio)} />
                  <Campo titulo="Cliente" valor={texto(dados.cliente ?? dados.cliente_nome)} />
                  <Campo titulo="Localização" valor={texto(dados.localizacao)} />
                </dl>
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>Visão de discos</CardTitle></CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-1.5">
                  <p className="text-xs text-muted-foreground">Utilização de CPU</p>
                  <Barra valor={ultima?.cpu_percent} cor="bg-blue-500" />
                </div>
                <div className="space-y-1.5">
                  <p className="text-xs text-muted-foreground">Utilização de memória</p>
                  <Barra valor={ultima?.memoria_percent} cor="bg-violet-500" />
                </div>
                <div className="space-y-1.5">
                  <p className="text-xs text-muted-foreground">Espaço livre em disco</p>
                  <Barra valor={ultima?.disco_livre_percent} cor="bg-emerald-500" />
                </div>
                {dados.observacoes ? (
                  <div className="rounded-md border border-border/60 p-3 text-sm">
                    <p className="mb-1 text-xs font-medium text-muted-foreground">Observações</p>
                    <p className="whitespace-pre-wrap">{dados.observacoes}</p>
                  </div>
                ) : null}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <CardTitle>Período das métricas</CardTitle>
              <div className="flex items-center gap-2">
                <Select
                  aria-label="Período das métricas"
                  className="h-8 w-32"
                  value={horas}
                  onChange={(evento) => setHoras(Number(evento.target.value))}
                >
                  <option value={6}>Últimas 6h</option>
                  <option value={24}>Últimas 24h</option>
                  <option value={72}>Últimas 72h</option>
                  <option value={168}>Últimos 7d</option>
                </Select>
                <Button variant="ghost" size="icon" aria-label="Atualizar métricas" onClick={() => void metricas.recarregar()}>
                  <RefreshCw />
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              {pontosGrafico.length === 0 ? (
                <EmptyState
                  titulo="Sem métricas"
                  descricao="Nenhuma coleta disponível neste período."
                />
              ) : (
                <>
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={pontosGrafico} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
                        <defs>
                          <linearGradient id="gradCpu" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                            <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.02} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-border" />
                        <XAxis dataKey="rotulo" tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" />
                        <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" />
                        <Tooltip contentStyle={{ fontSize: 12 }} />
                        <Area type="monotone" dataKey="cpu_percent" name="CPU" stroke="#3b82f6" fill="url(#gradCpu)" strokeWidth={2} />
                        <Area type="monotone" dataKey="ram_percent" name="Memória RAM" stroke="#8b5cf6" fill="transparent" strokeWidth={2} />
                        <Area type="monotone" dataKey="disco_livre_min_percent" name="Disco livre" stroke="#10b981" fill="transparent" strokeWidth={2} />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-4 text-xs text-muted-foreground">
                    <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-blue-500" /> CPU</span>
                    <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-violet-500" /> Memória RAM</span>
                    <span className="flex items-center gap-1"><i className="h-2 w-2 rounded-full bg-emerald-500" /> Disco livre</span>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="hardware" className="grid gap-4 xl:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Hardware / SO</CardTitle></CardHeader>
            <CardContent>
              <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
                <Campo titulo="Fabricante" valor={texto(dados.fabricante)} />
                <Campo titulo="Modelo" valor={texto(dados.modelo)} />
                <Campo titulo="Serial" valor={texto(dados.serial)} />
                <Campo titulo="Sistema" valor={texto(dados.sistema_operacional)} />
                <Campo titulo="Versão" valor={texto(dados.versao)} />
                <Campo titulo="Build" valor={texto(dados.build)} />
                <Campo titulo="Arquitetura" valor={texto(dados.arquitetura)} />
                <Campo titulo="Domínio" valor={texto(dados.dominio)} />
                <Campo titulo="Usuário de execução" valor={texto(dados.usuario_execucao)} />
                <Campo titulo="Última inicialização" valor={dataHora(dados.ultima_inicializacao)} />
              </dl>
            </CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Processador e memória</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
                <Campo titulo="Modelo da CPU" valor={texto(dados.cpu_modelo)} />
                <Campo titulo="Núcleos" valor={inteiro(dados.cpu_nucleos)} />
                <Campo titulo="Threads" valor={inteiro(dados.cpu_threads)} />
                <Campo titulo="Memória total" valor={bytes(dados.memoria_total_bytes)} />
                <Campo titulo="Utilização" valor={porcentagem(ultima?.cpu_percent)} />
                <Campo titulo="Uptime" valor={duracao(ultima?.uptime_segundos)} />
              </dl>
              <TituloSecao>Atualizações</TituloSecao>
              {(ultima?.atualizacoes ?? []).length === 0 ? (
                <p className="text-sm text-muted-foreground">Nenhuma atualização coletada.</p>
              ) : (
                <ul className="space-y-1 text-sm">
                  {ultima?.atualizacoes?.map((atualizacao, indice) => (
                    <li key={atualizacao.kb ?? indice} className="flex flex-wrap justify-between gap-2">
                      <span>{texto(atualizacao.titulo, atualizacao.kb)}</span>
                      <span className="text-muted-foreground">{dataHora(atualizacao.instalada_em)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="discos" className="space-y-4">
          <Card>
            <CardHeader><CardTitle>Volumes</CardTitle></CardHeader>
            <CardContent>
              {volumes.length === 0 ? (
                <EmptyState titulo="Nenhum volume coletado." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Unidade</TableHead>
                      <TableHead>Nome</TableHead>
                      <TableHead>Sistema de arquivos</TableHead>
                      <TableHead className="text-right">Capacidade</TableHead>
                      <TableHead className="text-right">Livre</TableHead>
                      <TableHead className="text-right">Livre (%)</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {volumes.map((volume, indice) => (
                      <TableRow key={`${volume.unidade ?? 'volume'}-${indice}`}>
                        <TableCell className="font-medium">{texto(volume.unidade)}</TableCell>
                        <TableCell>{texto(volume.nome_volume)}</TableCell>
                        <TableCell>{texto(volume.sistema_arquivos)}</TableCell>
                        <TableCell className="text-right">{bytes(volume.capacidade_bytes)}</TableCell>
                        <TableCell className="text-right">{bytes(volume.espaco_livre_bytes)}</TableCell>
                        <TableCell className="text-right">{porcentagem(volume.percentual_livre)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>

          <div className="grid gap-4 xl:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Discos físicos</CardTitle></CardHeader>
              <CardContent>
                {discos.length === 0 ? (
                  <EmptyState titulo="Nenhum disco físico coletado." />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow><TableHead>Modelo</TableHead><TableHead>Capacidade</TableHead><TableHead>Saúde</TableHead></TableRow>
                    </TableHeader>
                    <TableBody>
                      {discos.map((disco, indice) => (
                        <TableRow key={indice}>
                          <TableCell>{texto(disco.modelo ?? disco.model)}</TableCell>
                          <TableCell>{bytes(disco.capacidade_bytes ?? disco.capacity_bytes)}</TableCell>
                          <TableCell><StatusBadge status={texto(disco.status_saude ?? disco.status, '—')} /></TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader><CardTitle>Arquivos temporários</CardTitle></CardHeader>
              <CardContent>
                {temporarios.length === 0 ? (
                  <EmptyState titulo="Nenhum temporário coletado." />
                ) : (
                  <Table>
                    <TableHeader>
                      <TableRow>
                        <TableHead>Caminho</TableHead>
                        <TableHead className="text-right">Arquivos</TableHead>
                        <TableHead className="text-right">Tamanho</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {temporarios.map((temporario, indice) => (
                        <TableRow key={`${temporario.caminho ?? 'temp'}-${indice}`}>
                          <TableCell className="max-w-xs truncate">{texto(temporario.caminho)}</TableCell>
                          <TableCell className="text-right">{inteiro(temporario.quantidade_arquivos)}</TableCell>
                          <TableCell className="text-right">{bytes(temporario.bytes)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        <TabsContent value="rede">
          <Card>
            <CardHeader><CardTitle>Configuração de rede</CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-2 xl:grid-cols-3">
                <Campo titulo="IP" valor={texto(rede?.ip ?? dados.ultimo_ip)} />
                <Campo titulo="MAC" valor={texto(rede?.mac ?? dados.mac_address)} />
                <Campo titulo="Gateway" valor={texto(rede?.gateway)} />
                <Campo titulo="DHCP" valor={texto(rede?.dhcp)} />
                <Campo titulo="DNS" valor={(rede?.dns ?? []).join(', ') || '—'} />
                <Campo titulo="Domínio" valor={texto(dados.dominio)} />
              </dl>
              <TituloSecao>Interfaces</TituloSecao>
              {(rede?.interfaces ?? []).length === 0 ? (
                <EmptyState titulo="Nenhuma interface coletada." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow><TableHead>Nome</TableHead><TableHead>Status</TableHead><TableHead className="text-right">Velocidade</TableHead></TableRow>
                  </TableHeader>
                  <TableBody>
                    {rede?.interfaces?.map((interfaceRede, indice) => (
                      <TableRow key={`${interfaceRede.nome ?? 'if'}-${indice}`}>
                        <TableCell>{texto(interfaceRede.nome)}</TableCell>
                        <TableCell><StatusBadge status={texto(interfaceRede.status, '—')} /></TableCell>
                        <TableCell className="text-right">{inteiro(interfaceRede.velocidade_mbps)} Mbps</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="servicos">
          <Card>
            <CardHeader><CardTitle>Serviços</CardTitle></CardHeader>
            <CardContent>
              {itensServicos.length === 0 ? (
                <EmptyState titulo="Nenhum serviço coletado." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Serviço</TableHead>
                      <TableHead>Nome amigável</TableHead>
                      <TableHead>Estado</TableHead>
                      <TableHead>Inicialização</TableHead>
                      <TableHead className="text-right">Crítico</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {itensServicos.map((servico) => (
                      <TableRow key={servico.id ?? servico.nome}>
                        <TableCell>{texto(servico.nome)}</TableCell>
                        <TableCell>{texto(servico.nome_amigavel)}</TableCell>
                        <TableCell><StatusBadge status={texto(servico.estado, '—')} /></TableCell>
                        <TableCell>{texto(servico.tipo_inicializacao)}</TableCell>
                        <TableCell className="text-right">{texto(servico.critico)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="processos">
          <Card>
            <CardHeader><CardTitle>Processos</CardTitle></CardHeader>
            <CardContent>
              {itensProcessos.length === 0 ? (
                <EmptyState titulo="Nenhum processo coletado." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Processo</TableHead>
                      <TableHead className="text-right">PID</TableHead>
                      <TableHead className="text-right">Memória</TableHead>
                      <TableHead className="text-right">CPU</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {itensProcessos.map((processo, indice) => (
                      <TableRow key={processo.id ?? `${processo.nome}-${indice}`}>
                        <TableCell className="font-medium">{texto(processo.nome)}</TableCell>
                        <TableCell className="text-right">{inteiro(processo.pid)}</TableCell>
                        <TableCell className="text-right">{bytes(processo.memoria_bytes)}</TableCell>
                        <TableCell className="text-right">{porcentagem(processo.cpu_percent)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="eventos">
          <Card>
            <CardHeader><CardTitle>Eventos</CardTitle></CardHeader>
            <CardContent>
              <EventosTabela id={id} />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="alertas">
          <Card>
            <CardHeader><CardTitle>Alertas</CardTitle></CardHeader>
            <CardContent>
              {itensAlertas.length === 0 ? (
                <EmptyState titulo="Nenhum alerta para este computador." />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Alerta</TableHead>
                      <TableHead>Severidade</TableHead>
                      <TableHead>Status</TableHead>
                      <TableHead>Criado em</TableHead>
                      <TableHead className="text-right">Ações</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {itensAlertas.map((alerta) => (
                      <TableRow key={alerta.id}>
                        <TableCell className="max-w-sm">
                          <p className="font-medium">{texto(alerta.titulo, texto(alerta.codigo, `Alerta #${alerta.id}`))}</p>
                          <p className="truncate text-xs text-muted-foreground">{texto(alerta.categoria)}</p>
                        </TableCell>
                        <TableCell><StatusBadge status={alerta.severidade} /></TableCell>
                        <TableCell><StatusBadge status={alerta.status} /></TableCell>
                        <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(alerta.criado_em)}</TableCell>
                        <TableCell className="text-right">
                          <Button
                            variant="link"
                            size="sm"
                            onClick={() => {
                              setErroAcao(null)
                              setAlertaSelecionado(alerta)
                              setNovoStatus(alerta.status)
                              setResponsavel(alerta.responsavel ?? '')
                            }}
                          >
                            Alterar status
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="historico">
          <Card className="overflow-hidden">
            <CardHeader><CardTitle>Histórico / Coletas</CardTitle></CardHeader>
            {itensColetas.length === 0 ? (
              <CardContent><EmptyState titulo="Nenhuma coleta registrada." /></CardContent>
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>ID</TableHead>
                      <TableHead>Coletado em</TableHead>
                      <TableHead>Origem</TableHead>
                      <TableHead>Detalhes</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {itensColetas.map((coleta) => (
                      <TableRow key={coleta.id}>
                        <TableCell>#{coleta.id}</TableCell>
                        <TableCell className="whitespace-nowrap">{dataHora(coleta.coletado_em)}</TableCell>
                        <TableCell>{texto(coleta.agente ?? coleta.origem)}</TableCell>
                        <TableCell className="text-xs text-muted-foreground">
                          CPU {porcentagem(coleta.cpu_percent)} · RAM {porcentagem(coleta.memoria_percent)} · Disco {porcentagem(coleta.disco_livre_percent)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  pagina={coletas.data?.pagina ?? coletasPagina}
                  paginas={coletas.data?.paginas ?? 1}
                  total={coletas.data?.total}
                  porPagina={coletas.data?.por_pagina}
                  aoMudar={setColetasPagina}
                />
              </>
            )}
          </Card>
        </TabsContent>

        {/* NOVA ABA: Diagnóstico e Saúde */}
        <TabsContent value="diagnostico" className="space-y-6">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0">
              <CardTitle>Diagnóstico e Saúde</CardTitle>
              <div className="flex gap-2">
                <Select
                  aria-label="Filtrar por gravidade"
                  className="h-8 w-32"
                  value={severidadeFiltro}
                  onChange={(evento) => setSeveridadeFiltro(Number(evento.target.value))}
                >
                  <option value={undefined}>Todos</option>
                  <option value={0}>Informacional</option>
                  <option value={1}>Atenção</option>
                  <option value={2}>Crítico</option>
                </Select>
                <Select
                  aria-label="Filtrar por categoria"
                  className="h-8 w-32"
                  value={categoriaFiltro}
                  onChange={(evento) => setCategoriaFiltro(evento.target.value as string)}
                >
                  <option value="">Todas</option>
                  <option value="Windows">Windows</option>
                  <option value="Aplicativos">Aplicativos</option>
                  <option value="Armazenamento">Armazenamento</option>
                  <option value="Memória">Memória</option>
                  <option value="Processador">Processador</option>
                  <option value="Rede">Rede</option>
                </Select>
              </div>
            </CardHeader>
          </Card>

          {/* Indicadores de saúde */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
            {indicadores.map((ind, idx) => (
              <Card key={idx} className="p-4">
                <div className="text-xs text-muted-foreground mb-2">{ind.titulo}</div>
                <Barra valor={ind.porcentagem} cor={ind.cor} />
                <p className="text-xs text-muted-foreground mt-1">{ind.descricao || ''}</p>
              </Card>
            ))}
          </div>

          {/* Lista de diagnósticos ativos */}
          <Card>
            <CardHeader>
              <CardTitle>Diagnósticos ativos</CardTitle>
            </CardHeader>
            <CardContent>
              {diagnosticosFiltrados.length === 0 ? (
                <EmptyState
                  titulo="Nenhum diagnóstico ativo"
                  descricao="Nenhum diagnóstico foi gerado ainda. As coletas futuras gerarão diagnósticos baseados nas regras configuradas."
                />
              ) : (
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Problema</TableHead>
                      <TableHead>Gravidade</TableHead>
                      <TableHead>Data</TableHead>
                      <TableHead className="text-right">Status</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {diagnosticosFiltrados.map((d) => (
                      <TableRow key={d.key}>
                        <TableCell>
                          <p className="font-medium">{d.titulo}</p>
                          <p className="truncate text-xs text-muted-foreground">{d.codigo}</p>
                        </TableCell>
                        <TableCell><StatusBadge status={d.severidade} /></TableCell>
                        <TableCell className="text-xs text-muted-foreground">{texto(d.criado_em)}</TableCell>
                        <TableCell className="text-right">
                          <StatusBadge status={d.status} />
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              )}
            </CardContent>
          </Card>
        </TabsContent>

      </Tabs>

      <Dialog open={dialogoEdicao} onOpenChange={setDialogoEdicao}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Editar computador</DialogTitle>
            <DialogDescription>Altere os dados cadastrais deste computador.</DialogDescription>
          </DialogHeader>
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="nome-amigavel">Nome amigável</Label>
              <Input
                id="nome-amigavel"
                value={formulario.nome_amigavel}
                onChange={(evento) => setFormulario({ ...formulario, nome_amigavel: evento.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="cliente-computador">Cliente</Label>
              <Select
                id="cliente-computador"
                value={formulario.cliente_id}
                onChange={(evento) => setFormulario({ ...formulario, cliente_id: evento.target.value })}
              >
                <option value="">Sem cliente</option>
                {clientes.data?.map((cliente) => (
                  <option key={cliente.id} value={cliente.id}>{cliente.nome}</option>
                ))}
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="localizacao">Localização</Label>
              <Input
                id="localizacao"
                value={formulario.localizacao}
                onChange={(evento) => setFormulario({ ...formulario, localizacao: evento.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="status-computador">Status</Label>
              <Select
                id="status-computador"
                value={formulario.status}
                onChange={(evento) => setFormulario({ ...formulario, status: evento.target.value as StatusComputador })}
              >
                <option value="online">Online</option>
                <option value="offline">Offline</option>
                <option value="atencao">Atenção</option>
                <option value="critico">Crítico</option>
              </Select>
            </div>
            <div className="space-y-2 sm:col-span-2">
              <Label htmlFor="observacoes">Observações</Label>
              <textarea
                id="observacoes"
                className="flex min-h-20 w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                value={formulario.observacoes}
                onChange={(evento) => setFormulario({ ...formulario, observacoes: evento.target.value })}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogoEdicao(false)}>Cancelar</Button>
            <Button onClick={() => void salvarComputador()} disabled={salvando}>
              {salvando ? 'Salvando...' : 'Salvar'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={alertaSelecionado !== null} onOpenChange={(aberto) => !aberto && setAlertaSelecionado(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Alterar status do alerta {alertaSelecionado?.id ?? ''}</DialogTitle>
            <DialogDescription>
              {texto(alertaSelecionado?.titulo, texto(alertaSelecionado?.codigo, 'Informações do diagnóstico'))}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            {alertaSelecionado ? (
              <div className="rounded-md border border-border p-3 text-sm">
                <dl className="grid gap-2 sm:grid-cols-2">
                  <Campo titulo="Categoria" valor={texto(alertaSelecionado.categoria)} />
                  <Campo titulo="Ocorrências" valor={inteiro(alertaSelecionado.ocorrencias)} />
                  <Campo titulo="Causa provável" valor={texto(alertaSelecionado.causa_provavel)} classe="sm:col-span-2" />
                  <Campo titulo="Recomendação" valor={texto(alertaSelecionado.recomendacao)} classe="sm:col-span-2" />
                </dl>
              </div>
            ) : null}
            <div className="space-y-2">
              <Label htmlFor="novo-status">Novo status</Label>
              <Select
                id="novo-status"
                value={novoStatus}
                onChange={(evento) => setNovoStatus(evento.target.value as StatusAlerta)}
              >
                <option value="aberto">Aberto</option>
                <option value="em_analise">Em análise</option>
                <option value="resolvido">Resolvido</option>
                <option value="ignorado">Ignorado</option>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="responsavel">Nome de quem está tratando</Label>
              <Input
                id="responsavel"
                value={responsavel}
                onChange={(evento) => setResponsavel(evento.target.value)}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAlertaSelecionado(null)}>Cancelar</Button>
            <Button onClick={() => void salvarAlerta()} disabled={salvando}>
              {salvando ? 'Salvando...' : 'Salvar'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function EventosTabela({ id }: { id: number }) {
  const eventos = useResource(() => api.eventosComputador(id, { pagina: 1, por_pagina: 20 }), [id])
  const itens = eventos.data?.itens ?? []

  if (itens.length === 0) return <EmptyState titulo="Nenhum evento registrado." />
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Quando</TableHead>
          <TableHead>Nível</TableHead>
          <TableHead>Log</TableHead>
          <TableHead className="max-w-lg">Mensagem</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {itens.map((evento) => (
          <TableRow key={evento.id}>
            <TableCell className="whitespace-nowrap">{relativo(evento.ultima_ocorrencia ?? evento.primeira_ocorrencia)}</TableCell>
            <TableCell><StatusBadge status={texto(evento.nivel, '—')} /></TableCell>
            <TableCell>{texto(evento.log)}</TableCell>
            <TableCell className="max-w-lg truncate">{texto(evento.mensagem)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}