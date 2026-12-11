import {
  ArrowRight,
  BarChart,
  BellRing,
  CircleAlert,
  MonitorX,
  RefreshCw,
  ShieldAlert,
  Wifi,
  type LucideIcon,
} from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PageHeader } from '@/components/ui/page-header'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState } from '@/components/ui/empty-state'
import { Skeleton } from '@/components/ui/skeleton'
import { StatusBadge } from '@/components/ui/badge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, type Metrica } from '@/lib/api'
import { inteiro, porcentagem, relativo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'
import { cn } from '@/lib/utils'

interface Kpi {
  titulo: string
  valor: string
  icone: LucideIcon
  classe: string
}

const METRICAS: Array<{ valor: Metrica; titulo: string; descricao: string; cor: string }> = [
  { valor: 'cpu', titulo: 'CPU', descricao: 'Utilização média de processador', cor: '#3b82f6' },
  { valor: 'ram', titulo: 'Memória RAM', descricao: 'Utilização média de memória', cor: '#8b5cf6' },
  { valor: 'alertas', titulo: 'Alertas', descricao: 'Alertas registrados', cor: '#f59e0b' },
  { valor: 'computadores', titulo: 'Computadores', descricao: 'Computadores ativos', cor: '#10b981' },
]

export function Dashboard() {
  const [metrica, setMetrica] = useState<Metrica>('cpu')
  const resumo = useResource(() => api.dashboardResumo(), [])
  const serie = useResource(() => api.dashboardSeries(24, metrica), [metrica])

  const dados = resumo.data
  const kpis: Kpi[] = [
    {
      titulo: 'Total de computadores',
      valor: inteiro(dados?.total_computadores ?? 0),
      icone: BarChart,
      classe: 'bg-primary/10 text-primary',
    },
    {
      titulo: 'Online',
      valor: inteiro(dados?.online ?? 0),
      icone: Wifi,
      classe: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
    },
    {
      titulo: 'Offline',
      valor: inteiro(dados?.offline ?? 0),
      icone: MonitorX,
      classe: 'bg-sky-500/10 text-sky-600 dark:text-sky-400',
    },
    {
      titulo: 'Em atenção',
      valor: inteiro(dados?.atencao ?? 0),
      icone: CircleAlert,
      classe: 'bg-amber-500/10 text-amber-600 dark:text-amber-400',
    },
    {
      titulo: 'Críticos',
      valor: inteiro(dados?.critico ?? 0),
      icone: ShieldAlert,
      classe: 'bg-red-500/10 text-red-600 dark:text-red-400',
    },
    {
      titulo: 'Alertas abertos',
      valor: inteiro(dados?.alertas_abertos ?? 0),
      icone: BellRing,
      classe: 'bg-primary/10 text-primary',
    },
    {
      titulo: 'Alertas críticos',
      valor: inteiro(dados?.alertas_criticos ?? 0),
      icone: ShieldAlert,
      classe: 'bg-red-500/10 text-red-600 dark:text-red-400',
    },
    {
      titulo: 'Discos críticos',
      valor: inteiro(dados?.discos_criticos ?? 0),
      icone: CircleAlert,
      classe: 'bg-amber-500/10 text-amber-600 dark:text-amber-400',
    },
  ]

  const metricaSelecionada = METRICAS.find((item) => item.valor === metrica) ?? METRICAS[0]
  const pontos = serie.data?.pontos ?? []

  async function atualizar() {
    await Promise.all([resumo.recarregar(), serie.recarregar()])
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Dashboard"
        descricao="Visão geral da infraestrutura Windows monitorada"
        acoes={
          <Button variant="outline" size="sm" onClick={() => void atualizar()}>
            <RefreshCw />
            Atualizar
          </Button>
        }
      />

      {resumo.error ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {resumo.error}
        </div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {resumo.loading && !dados
          ? Array.from({ length: 8 }).map((_, indice) => <Skeleton key={indice} className="h-24" />)
          : kpis.map((kpi) => {
              const Icone = kpi.icone
              return (
                <Card key={kpi.titulo}>
                  <CardContent className="flex items-center gap-4 p-4">
                    <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-lg', kpi.classe)}>
                      <Icone className="h-5 w-5" />
                    </div>
                    <div className="min-w-0">
                      <p className="truncate text-xs text-muted-foreground">{kpi.titulo}</p>
                      <p className="text-2xl font-semibold tabular-nums">{kpi.valor}</p>
                    </div>
                  </CardContent>
                </Card>
              )
            })}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <Card>
          <CardContent className="flex items-center justify-between gap-4 p-4">
            <div>
              <p className="text-xs text-muted-foreground">CPU média</p>
              <p className="text-2xl font-semibold tabular-nums">{porcentagem(dados?.cpu_media)}</p>
            </div>
            <BarChart className="h-5 w-5 text-muted-foreground" />
          </CardContent>
        </Card>
        <Card>
          <CardContent className="flex items-center justify-between gap-4 p-4">
            <div>
              <p className="text-xs text-muted-foreground">RAM média</p>
              <p className="text-2xl font-semibold tabular-nums">{porcentagem(dados?.ram_media)}</p>
            </div>
            <BarChart className="h-5 w-5 text-muted-foreground" />
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <div className="space-y-1">
              <CardTitle>Séries temporais</CardTitle>
              <p className="text-sm text-muted-foreground">{metricaSelecionada.descricao}</p>
            </div>
            <Button variant="outline" size="sm" onClick={() => void serie.recarregar()}>
              <RefreshCw />
              Atualizar
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              {METRICAS.map((item) => (
                <Button
                  key={item.valor}
                  type="button"
                  variant={metrica === item.valor ? 'default' : 'outline'}
                  size="sm"
                  onClick={() => setMetrica(item.valor)}
                >
                  {item.titulo}
                </Button>
              ))}
            </div>

            {serie.loading && pontos.length === 0 ? (
              <Skeleton className="h-64 w-full" />
            ) : pontos.length === 0 ? (
              <EmptyState titulo="Sem dados no período" descricao="Aguardando novas coletas dos agentes." />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={pontos} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
                    <defs>
                      <linearGradient id="gradDashboard" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor={metricaSelecionada.cor} stopOpacity={0.35} />
                        <stop offset="95%" stopColor={metricaSelecionada.cor} stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-border" />
                    <XAxis dataKey="rotulo" tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" />
                    <YAxis tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" />
                    <Tooltip contentStyle={{ fontSize: 12 }} />
                    <Area
                      type="monotone"
                      dataKey="valor"
                      name={metricaSelecionada.titulo}
                      stroke={metricaSelecionada.cor}
                      fill="url(#gradDashboard)"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
            <p className="text-xs text-muted-foreground">Unidade: {serie.data?.unidade ?? '—'}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle>Últimas ocorrências</CardTitle>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/alertas">
                Ver alertas
                <ArrowRight />
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            {(dados?.ultimas_ocorrencias ?? []).length === 0 ? (
              <EmptyState titulo="Nenhuma ocorrência aberta." descricao="Novos diagnósticos aparecerão aqui." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Computador</TableHead>
                    <TableHead>Alerta</TableHead>
                    <TableHead>Severidade</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Quando</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {dados?.ultimas_ocorrencias.map((ocorrencia) => (
                    <TableRow key={ocorrencia.id}>
                      <TableCell className="whitespace-nowrap">
                        {ocorrencia.computador_id ? (
                          <Link className="font-medium hover:underline" to={`/computadores/${ocorrencia.computador_id}`}>
                            {texto(ocorrencia.hostname, `#${ocorrencia.computador_id}`)}
                          </Link>
                        ) : (
                          texto(ocorrencia.hostname)
                        )}
                      </TableCell>
                      <TableCell className="max-w-56 truncate">{texto(ocorrencia.titulo, texto(ocorrencia.codigo, `Alerta #${ocorrencia.id}`))}</TableCell>
                      <TableCell><StatusBadge status={ocorrencia.severidade} /></TableCell>
                      <TableCell><StatusBadge status={ocorrencia.status} /></TableCell>
                      <TableCell className="whitespace-nowrap text-right text-muted-foreground">
                        {relativo(ocorrencia.criado_em)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
