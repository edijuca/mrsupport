import { Computer, RefreshCw, Search } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/ui/page-header'
import { Badge, StatusBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { EmptyState } from '@/components/ui/empty-state'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Pagination } from '@/components/ui/pagination'
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, type StatusComputador } from '@/lib/api'
import { inteiro, relativo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

export function Computadores() {
  const [buscaInput, setBuscaInput] = useState('')
  const [busca, setBusca] = useState('')
  const [clienteId, setClienteId] = useState('')
  const [status, setStatus] = useState('')
  const [ordenar, setOrdenar] = useState('hostname')
  const [direcao, setDirecao] = useState('asc')
  const [pagina, setPagina] = useState(1)

  useEffect(() => {
    const temporizador = window.setTimeout(() => {
      setBusca(buscaInput)
      setPagina(1)
    }, 300)
    return () => window.clearTimeout(temporizador)
  }, [buscaInput])

  const clientes = useResource(() => api.clientes(true).then((resposta) => resposta.itens), [])
  const computadores = useResource(
    () =>
      api.computadores({
        busca,
        cliente_id: clienteId ? Number(clienteId) : undefined,
        status: status || undefined,
        ordenar,
        direcao,
        pagina,
        por_pagina: 20,
      }),
    [busca, clienteId, status, ordenar, direcao, pagina],
  )

  const itens = computadores.data?.itens ?? []

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Computadores"
        descricao="Frota monitorada, estados e última comunicação"
        acoes={
          <Button variant="outline" size="sm" onClick={() => void computadores.recarregar()}>
            <RefreshCw />
            Atualizar
          </Button>
        }
      />

      <Card>
        <CardContent className="pt-5">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <div className="space-y-2">
              <Label htmlFor="busca-computadores">Buscar</Label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
                <Input
                  id="busca-computadores"
                  className="pl-9"
                  placeholder="Buscar computadores"
                  value={buscaInput}
                  onChange={(evento) => setBuscaInput(evento.target.value)}
                />
              </div>
            </div>

            <div className="space-y-2">
              <Label htmlFor="filtro-cliente">Cliente</Label>
              <Select
                id="filtro-cliente"
                aria-label="Filtrar por cliente"
                value={clienteId}
                onChange={(evento) => {
                  setClienteId(evento.target.value)
                  setPagina(1)
                }}
              >
                <option value="">Todos os clientes</option>
                {clientes.data?.map((cliente) => (
                  <option key={cliente.id} value={cliente.id}>
                    {cliente.nome}
                  </option>
                ))}
              </Select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="filtro-status">Status</Label>
              <Select
                id="filtro-status"
                aria-label="Filtrar por status"
                value={status}
                onChange={(evento) => {
                  setStatus(evento.target.value)
                  setPagina(1)
                }}
              >
                <option value="">Todos os status</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
                <option value="atencao">Atenção</option>
                <option value="critico">Crítico</option>
              </Select>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-2">
                <Label htmlFor="ordenar">Ordenar por</Label>
                <Select
                  id="ordenar"
                  value={ordenar}
                  onChange={(evento) => {
                    setOrdenar(evento.target.value)
                    setPagina(1)
                  }}
                >
                  <option value="hostname">Hostname</option>
                  <option value="ultima_comunicacao">Última comunicação</option>
                  <option value="status">Status</option>
                  <option value="id">Criação</option>
                  <option value="cpu_modelo">Processador</option>
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="direcao">Direção</Label>
                <Select
                  id="direcao"
                  aria-label="Direção da ordenação"
                  value={direcao}
                  onChange={(evento) => {
                    setDirecao(evento.target.value)
                    setPagina(1)
                  }}
                >
                  <option value="asc">Crescente</option>
                  <option value="desc">Decrescente</option>
                </Select>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {computadores.error ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {computadores.error}
        </div>
      ) : null}

      <Card className="overflow-hidden">
        {computadores.loading && itens.length === 0 ? (
          <CardContent className="space-y-3 pt-5">
            {Array.from({ length: 6 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
          </CardContent>
        ) : itens.length === 0 ? (
          <EmptyState
            icone={<Computer className="h-8 w-8" />}
            titulo="Nenhum computador encontrado."
            descricao="Ajuste os filtros ou aguarde a primeira coleta dos agentes."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Computador</TableHead>
                <TableHead>Cliente</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Alertas</TableHead>
                <TableHead>Última comunicação</TableHead>
                <TableHead className="text-right">Ações</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {itens.map((computador) => (
                <TableRow key={computador.id}>
                  <TableCell>
                    <Link to={`/computadores/${computador.id}`} className="font-medium hover:underline">
                      {texto(computador.nome_amigavel, computador.hostname)}
                    </Link>
                    <p className="text-xs text-muted-foreground">
                      {texto(computador.hostname)} · {texto(computador.sistema_operacional)}
                    </p>
                  </TableCell>
                  <TableCell>{texto(computador.cliente ?? computador.cliente_nome)}</TableCell>
                  <TableCell><StatusBadge status={computador.status as StatusComputador} /></TableCell>
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-1">
                      <Badge variant="outline">{inteiro(computador.alertas_ativos ?? 0)}</Badge>
                      {(computador.alertas_criticos ?? 0) > 0 ? (
                        <Badge variant="destructive">{inteiro(computador.alertas_criticos)}</Badge>
                      ) : null}
                    </div>
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">
                    {relativo(computador.ultima_comunicacao)}
                  </TableCell>
                  <TableCell className="text-right">
                    <Button variant="link" size="sm" asChild>
                      <Link to={`/computadores/${computador.id}`}>Ver detalhes</Link>
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        {itens.length > 0 ? (
          <Pagination
            pagina={computadores.data?.pagina ?? pagina}
            paginas={computadores.data?.paginas ?? 1}
            total={computadores.data?.total}
            porPagina={computadores.data?.por_pagina}
            aoMudar={setPagina}
          />
        ) : null}
      </Card>
    </div>
  )
}
