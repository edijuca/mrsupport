import {
  BarChart,
  BellRing,
  CircleAlert,
  Cpu,
  HardDrive,
  MemoryStick,
  MonitorX,
  RefreshCw,
  ShieldAlert,
  Wifi,
  type LucideIcon,
} from 'lucide-react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { PageHeader } from '@/components/ui/page-header'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { api, type Metrica } from '@/lib/api'
import { inteiro } from '@/lib/format'
import { useResource } from '@/lib/useResource'
import { cn } from '@/lib/utils'

interface Kpi {
  titulo: string
  valor: string
  icone: LucideIcon
  classe: string
}

const GRAFICOS: Array<{ metrica: Metrica; titulo: string; descricao: string; cor: string; icone: LucideIcon }> = [
  { metrica: 'cpu', titulo: 'Processador (CPU)', descricao: 'Utilizacao media de CPU', cor: '#3b82f6', icone: Cpu },
  { metrica: 'ram', titulo: 'Memoria RAM', descricao: 'Utilizacao media de memoria', cor: '#8b5cf6', icone: MemoryStick },
  { metrica: 'disco', titulo: 'Disco (HD/SSD)', descricao: 'Uso medio de disco', cor: '#f59e0b', icone: HardDrive },
]

function GraficoMetrica({ metrica, titulo, descricao, cor, icone: Icone }: { metrica: Metrica; titulo: string; descricao: string; cor: string; icone: LucideIcon }) {
  const serie = useResource(() => api.dashboardSeries(24, metrica), [metrica])
  const pontos = serie.data?.pontos ?? []

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <div className="space-y-1">
          <CardTitle className="flex items-center gap-2">
            <Icone className="h-4 w-4" style={{ color: cor }} />
            {titulo}
          </CardTitle>
          <p className="text-sm text-muted-foreground">{descricao}</p>
        </div>
        <Button variant="outline" size="sm" onClick={() => void serie.recarregar()}>
          <RefreshCw />
          Atualizar
        </Button>
      </CardHeader>
      <CardContent>
        {serie.loading && pontos.length === 0 ? (
          <Skeleton className="h-48 w-full" />
        ) : pontos.length === 0 ? (
          <div className="flex h-48 items-center justify-center text-sm text-muted-foreground">
            Sem dados no periodo
          </div>
        ) : (
          <div className="h-48 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={pontos} margin={{ top: 10, right: 8, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id={'grad' + metrica} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor={cor} stopOpacity={0.35} />
                    <stop offset="95%" stopColor={cor} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="currentColor" className="text-border" />
                <XAxis dataKey="rotulo" tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" />
                <YAxis tick={{ fontSize: 11 }} stroke="currentColor" className="text-muted-foreground" domain={[0, 100]} />
                <Tooltip contentStyle={{ fontSize: 12 }} />
                <Area
                  type="monotone"
                  dataKey="valor"
                  name={titulo}
                  stroke={cor}
                  fill={'url(#grad' + metrica + ')'}
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        )}
        <p className="mt-1 text-xs text-muted-foreground">Ultimas 24 horas</p>
      </CardContent>
    </Card>
  )
}

export function Dashboard() {
  const resumo = useResource(() => api.dashboardResumo(), [])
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
      titulo: 'Em atencao',
      valor: inteiro(dados?.atencao ?? 0),
      icone: CircleAlert,
      classe: 'bg-amber-500/10 text-amber-600 dark:text-amber-400',
    },
    {
      titulo: 'Criticos',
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
      titulo: 'Alertas criticos',
      valor: inteiro(dados?.alertas_criticos ?? 0),
      icone: ShieldAlert,
      classe: 'bg-red-500/10 text-red-600 dark:text-red-400',
    },
    {
      titulo: 'Discos criticos',
      valor: inteiro(dados?.discos_criticos ?? 0),
      icone: CircleAlert,
      classe: 'bg-amber-500/10 text-amber-600 dark:text-amber-400',
    },
  ]

  async function atualizar() {
    await resumo.recarregar()
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Dashboard"
        descricao="Visao geral da infraestrutura Windows monitorada"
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

      <div>
        <h2 className="mb-3 text-lg font-semibold">Servidor</h2>
        <div className="grid gap-4 lg:grid-cols-3">
        {GRAFICOS.map((g) => (
          <GraficoMetrica
            key={g.metrica}
            metrica={g.metrica}
            titulo={g.titulo}
            descricao={g.descricao}
            cor={g.cor}
            icone={g.icone}
          />
        ))}
        </div>
      </div>
    </div>
  )
}
