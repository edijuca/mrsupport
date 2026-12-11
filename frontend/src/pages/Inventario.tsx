import { Boxes, Computer, RefreshCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/ui/page-header'
import { StatusBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { EmptyState } from '@/components/ui/empty-state'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, type Contagem } from '@/lib/api'
import { inteiro, relativo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

function ListaContagens({ titulo, itens }: { titulo: string; itens: Contagem[] }) {
  const maior = Math.max(1, ...itens.map((item) => item.total))
  return (
    <Card>
      <CardHeader><CardTitle>{titulo}</CardTitle></CardHeader>
      <CardContent>
        {itens.length === 0 ? (
          <EmptyState titulo="Nenhum dado disponível." />
        ) : (
          <ul className="space-y-2 text-sm">
            {itens.map((item) => (
              <li key={item.nome} className="space-y-1">
                <div className="flex items-center justify-between gap-3">
                  <span className="truncate">{texto(item.nome)}</span>
                  <span className="tabular-nums text-muted-foreground">{inteiro(item.total)}</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-primary"
                    style={{ width: `${Math.max(2, Math.round((item.total / maior) * 100))}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}

export function Inventario() {
  const resumo = useResource(() => api.inventarioResumo(), [])
  const computadores = useResource(
    () => api.computadores({ por_pagina: 200, ordenar: 'hostname' }).then((resposta) => resposta.itens),
    [],
  )

  const itens = computadores.data ?? []
  const dados = resumo.data
  const contagem = {
    online: itens.filter((item) => item.status === 'online').length,
    offline: itens.filter((item) => item.status === 'offline').length,
    atencao: itens.filter((item) => item.status === 'atencao').length,
    critico: itens.filter((item) => item.status === 'critico').length,
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Inventário"
        descricao="Composição da frota por fabricante, sistema operacional e cliente"
        acoes={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void Promise.all([resumo.recarregar(), computadores.recarregar()])}
          >
            <RefreshCw /> Atualizar
          </Button>
        }
      />

      {resumo.error ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{resumo.error}</div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {[
          { titulo: 'Total de computadores', valor: dados?.total_computadores ?? 0, icone: Computer },
          { titulo: 'Online', valor: contagem.online, status: 'online' },
          { titulo: 'Offline', valor: contagem.offline, status: 'offline' },
          { titulo: 'Atenção', valor: contagem.atencao, status: 'atencao' },
          { titulo: 'Crítico', valor: contagem.critico, status: 'critico' },
        ].map((cartao) => (
          <Card key={cartao.titulo}>
            <CardContent className="space-y-1 p-4">
              <p className="text-xs text-muted-foreground">{cartao.titulo}</p>
              <p className="text-2xl font-semibold tabular-nums">{inteiro(cartao.valor)}</p>
              {'status' in cartao && cartao.status ? <StatusBadge status={cartao.status} /> : null}
            </CardContent>
          </Card>
        ))}
      </div>

      {resumo.loading && !dados ? (
        <div className="grid gap-4 md:grid-cols-3">
          {Array.from({ length: 3 }).map((_, indice) => <Skeleton key={indice} className="h-56" />)}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-3">
          <ListaContagens titulo="Por fabricante" itens={dados?.por_fabricante ?? []} />
          <ListaContagens titulo="Por sistema operacional" itens={dados?.por_sistema_operacional ?? []} />
          <ListaContagens titulo="Por cliente" itens={dados?.por_cliente ?? []} />
        </div>
      )}

      <Card className="overflow-hidden">
        <CardHeader className="flex flex-row items-center justify-between space-y-0">
          <CardTitle>Computadores inventariados</CardTitle>
          <span className="text-sm text-muted-foreground">
            {inteiro(dados?.sem_cliente ?? 0)} sem cliente
          </span>
        </CardHeader>
        {itens.length === 0 ? (
          <CardContent><EmptyState icone={<Boxes className="h-8 w-8" />} titulo="Nenhum computador inventariado." /></CardContent>
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Computador</TableHead>
                <TableHead>Cliente</TableHead>
                <TableHead>Fabricante / modelo</TableHead>
                <TableHead>Sistema operacional</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Comunicação</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {itens.map((computador) => (
                <TableRow key={computador.id}>
                  <TableCell>
                    <Link className="font-medium hover:underline" to={`/computadores/${computador.id}`}>
                      {texto(computador.nome_amigavel, computador.hostname)}
                    </Link>
                  </TableCell>
                  <TableCell>{texto(computador.cliente ?? computador.cliente_nome)}</TableCell>
                  <TableCell>{texto(computador.fabricante)} {texto(computador.modelo)}</TableCell>
                  <TableCell>{texto(computador.sistema_operacional)}</TableCell>
                  <TableCell><StatusBadge status={computador.status} /></TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">{relativo(computador.ultima_comunicacao)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Card>
    </div>
  )
}
