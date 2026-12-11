import { BellRing, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { PageHeader } from '@/components/ui/page-header'
import { StatusBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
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
import { api, mensagemErro, type Alerta, type StatusAlerta } from '@/lib/api'
import { dataHora, inteiro, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

function jsonTexto(valor: unknown): string {
  if (valor === null || valor === undefined) return '—'
  if (typeof valor === 'string') return valor
  try {
    return JSON.stringify(valor, null, 2)
  } catch {
    return String(valor)
  }
}

export function Alertas() {
  const [buscaComputador, setBuscaComputador] = useState('')
  const [computadorId, setComputadorId] = useState('')
  const [severidade, setSeveridade] = useState('')
  const [categoria, setCategoria] = useState('')
  const [status, setStatus] = useState('')
  const [de, setDe] = useState('')
  const [ate, setAte] = useState('')
  const [pagina, setPagina] = useState(1)
  const [alertaDetalhe, setAlertaDetalhe] = useState<Alerta | null>(null)
  const [alertaStatus, setAlertaStatus] = useState<Alerta | null>(null)
  const [novoStatus, setNovoStatus] = useState<StatusAlerta>('em_analise')
  const [responsavel, setResponsavel] = useState('')
  const [salvando, setSalvando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    const temporizador = window.setTimeout(() => {
      setComputadorId(buscaComputador)
      setPagina(1)
    }, 300)
    return () => window.clearTimeout(temporizador)
  }, [buscaComputador])

  const computadores = useResource(
    () => api.computadores({ por_pagina: 200, ordenar: 'hostname' }).then((resposta) => resposta.itens),
    [],
  )
  const resumo = useResource(() => api.alertasResumo(), [])
  const alertas = useResource(
    () =>
      api.alertas({
        computador_id: computadorId ? Number(computadorId) : undefined,
        severidade: severidade || undefined,
        categoria: categoria || undefined,
        status: status || undefined,
        de: de ? `${de}T00:00:00Z` : undefined,
        ate: ate ? `${ate}T23:59:59Z` : undefined,
        pagina,
        por_pagina: 20,
      }),
    [computadorId, severidade, categoria, status, de, ate, pagina],
  )

  const itens = alertas.data?.itens ?? []
  const dadosResumo = resumo.data

  async function salvarStatus() {
    if (!alertaStatus) return
    setErro(null)
    setSalvando(true)
    try {
      await api.salvarAlerta(alertaStatus.id, { status: novoStatus, responsavel: responsavel || null })
      setAlertaStatus(null)
      await Promise.all([alertas.recarregar(), resumo.recarregar()])
    } catch (erroSalvar) {
      setErro(mensagemErro(erroSalvar))
    } finally {
      setSalvando(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Alertas"
        descricao="Diagnósticos detectados, severidades e status de tratamento"
        acoes={
          <Button
            variant="outline"
            size="sm"
            onClick={() => void Promise.all([alertas.recarregar(), resumo.recarregar()])}
          >
            <RefreshCw /> Atualizar
          </Button>
        }
      />

      {erro ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{erro}</div>
      ) : null}

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {[
          { titulo: 'Abertos', valor: dadosResumo?.abertos ?? 0 },
          { titulo: 'Críticos', valor: dadosResumo?.criticos ?? 0 },
          { titulo: 'Em análise', valor: dadosResumo?.por_status?.em_analise ?? 0 },
          { titulo: 'Resolvidos', valor: dadosResumo?.por_status?.resolvido ?? 0 },
        ].map((cartao) => (
          <Card key={cartao.titulo}>
            <CardContent className="flex items-center gap-3 p-4">
              <BellRing className="h-5 w-5 text-muted-foreground" />
              <div>
                <p className="text-xs text-muted-foreground">{cartao.titulo}</p>
                <p className="text-2xl font-semibold tabular-nums">{inteiro(cartao.valor)}</p>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardContent className="pt-5">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <div className="space-y-2">
              <Label htmlFor="filtro-alerta-computador">Filtrar por computador</Label>
              <Select
                id="filtro-alerta-computador"
                aria-label="Filtrar por computador"
                value={computadorId}
                onChange={(evento) => {
                  setComputadorId(evento.target.value)
                  setPagina(1)
                }}
              >
                <option value="">Todos os computadores</option>
                {computadores.data?.map((computador) => (
                  <option key={computador.id} value={computador.id}>{texto(computador.hostname)}</option>
                ))}
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="filtro-severidade">Severidade</Label>
              <Select
                id="filtro-severidade"
                value={severidade}
                onChange={(evento) => { setSeveridade(evento.target.value); setPagina(1) }}
              >
                <option value="">Todas</option>
                <option value="info">Informação</option>
                <option value="atencao">Atenção</option>
                <option value="critico">Crítico</option>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="filtro-categoria">Categoria</Label>
              <Input
                id="filtro-categoria"
                placeholder="Filtrar categoria"
                value={categoria}
                onChange={(evento) => { setCategoria(evento.target.value); setPagina(1) }}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="filtro-status-alerta">Filtrar por status</Label>
              <Select
                id="filtro-status-alerta"
                value={status}
                onChange={(evento) => { setStatus(evento.target.value); setPagina(1) }}
              >
                <option value="">Todos</option>
                <option value="aberto">Aberto</option>
                <option value="em_analise">Em análise</option>
                <option value="resolvido">Resolvido</option>
                <option value="ignorado">Ignorado</option>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="de-alerta">De</Label>
              <Input id="de-alerta" type="date" value={de} onChange={(evento) => { setDe(evento.target.value); setPagina(1) }} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="ate-alerta">Até</Label>
              <Input id="ate-alerta" type="date" value={ate} onChange={(evento) => { setAte(evento.target.value); setPagina(1) }} />
            </div>
          </div>
        </CardContent>
      </Card>

      {alertas.error ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{alertas.error}</div>
      ) : null}

      <Card className="overflow-hidden">
        {alertas.loading && itens.length === 0 ? (
          <CardContent className="space-y-3 pt-5">
            {Array.from({ length: 6 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
          </CardContent>
        ) : itens.length === 0 ? (
          <EmptyState
            icone={<BellRing className="h-8 w-8" />}
            titulo="Nenhum alerta encontrado com os filtros atuais."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Alerta</TableHead>
                <TableHead>Computador</TableHead>
                <TableHead>Severidade</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Ocorrências</TableHead>
                <TableHead>Criado em</TableHead>
                <TableHead>Responsável</TableHead>
                <TableHead className="text-right">Ações</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {itens.map((alerta) => (
                <TableRow key={alerta.id}>
                  <TableCell className="max-w-sm">
                    <p className="font-medium">{texto(alerta.titulo, texto(alerta.codigo, `Alerta #${alerta.id}`))}</p>
                    <p className="truncate text-xs text-muted-foreground">{texto(alerta.categoria)}</p>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {alerta.computador_id ? (
                      <Link className="hover:underline" to={`/computadores/${alerta.computador_id}`}>
                        {texto(alerta.hostname, `#${alerta.computador_id}`)}
                      </Link>
                    ) : (
                      '—'
                    )}
                  </TableCell>
                  <TableCell><StatusBadge status={alerta.severidade} /></TableCell>
                  <TableCell><StatusBadge status={alerta.status} /></TableCell>
                  <TableCell className="text-right">{inteiro(alerta.ocorrencias)}</TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(alerta.criado_em)}</TableCell>
                  <TableCell>{texto(alerta.responsavel)}</TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-1">
                      <Button
                        variant="link"
                        size="sm"
                        aria-label={`Ver detalhes do alerta ${alerta.id}`}
                        onClick={() => setAlertaDetalhe(alerta)}
                      >
                        Detalhes
                      </Button>
                      <Button
                        variant="link"
                        size="sm"
                        onClick={() => {
                          setErro(null)
                          setAlertaStatus(alerta)
                          setNovoStatus(alerta.status)
                          setResponsavel(alerta.responsavel ?? '')
                        }}
                      >
                        Status
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        {itens.length > 0 ? (
          <Pagination
            pagina={alertas.data?.pagina ?? pagina}
            paginas={alertas.data?.paginas ?? 1}
            total={alertas.data?.total}
            porPagina={alertas.data?.por_pagina}
            aoMudar={setPagina}
          />
        ) : null}
      </Card>

      <Dialog open={alertaDetalhe !== null} onOpenChange={(aberto) => !aberto && setAlertaDetalhe(null)}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Detalhe do alerta</DialogTitle>
            <DialogDescription>Informações completas do diagnóstico</DialogDescription>
          </DialogHeader>
          {alertaDetalhe ? (
            <div className="space-y-4 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={alertaDetalhe.severidade} />
                <StatusBadge status={alertaDetalhe.status} />
                <span className="text-muted-foreground">#{alertaDetalhe.id}</span>
              </div>
              <div>
                <h4 className="font-semibold">{texto(alertaDetalhe.titulo, texto(alertaDetalhe.codigo, 'Alerta'))}</h4>
                <p className="whitespace-pre-wrap text-muted-foreground">{texto(alertaDetalhe.descricao)}</p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <div><p className="text-xs text-muted-foreground">Categoria</p><p>{texto(alertaDetalhe.categoria)}</p></div>
                <div><p className="text-xs text-muted-foreground">Origem</p><p>{texto(alertaDetalhe.origem)}</p></div>
                <div><p className="text-xs text-muted-foreground">Criado em</p><p>{dataHora(alertaDetalhe.criado_em)}</p></div>
                <div><p className="text-xs text-muted-foreground">Ocorrências</p><p>{inteiro(alertaDetalhe.ocorrencias)}</p></div>
              </div>
              <div>
                <p className="mb-1 text-xs text-muted-foreground">Causa provável</p>
                <p className="whitespace-pre-wrap">{texto(alertaDetalhe.causa_provavel)}</p>
              </div>
              <div>
                <p className="mb-1 text-xs text-muted-foreground">Recomendação</p>
                <p className="whitespace-pre-wrap">{texto(alertaDetalhe.recomendacao)}</p>
              </div>
              <div>
                <p className="mb-1 text-xs text-muted-foreground">Evidências</p>
                <pre className="max-h-52 overflow-auto rounded-md bg-muted p-3 text-xs">{jsonTexto(alertaDetalhe.evidencias)}</pre>
              </div>
            </div>
          ) : null}
          <DialogFooter>
            <Button variant="outline" onClick={() => setAlertaDetalhe(null)}>Fechar</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={alertaStatus !== null} onOpenChange={(aberto) => !aberto && setAlertaStatus(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Alterar status do alerta</DialogTitle>
            <DialogDescription>Escolha o novo status e quem está tratando o diagnóstico.</DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="novo-status-alerta">Novo status</Label>
              <Select id="novo-status-alerta" value={novoStatus} onChange={(evento) => setNovoStatus(evento.target.value as StatusAlerta)}>
                <option value="aberto">Aberto</option>
                <option value="em_analise">Em análise</option>
                <option value="resolvido">Resolvido</option>
                <option value="ignorado">Ignorado</option>
              </Select>
            </div>
            <div className="space-y-2">
              <Label htmlFor="responsavel-alerta">Nome de quem está tratando</Label>
              <Input id="responsavel-alerta" value={responsavel} onChange={(evento) => setResponsavel(evento.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setAlertaStatus(null)}>Cancelar</Button>
            <Button onClick={() => void salvarStatus()} disabled={salvando}>{salvando ? 'Salvando...' : 'Salvar'}</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
