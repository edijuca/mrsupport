import { Check, RefreshCw, Save, SlidersHorizontal } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { PageHeader } from '@/components/ui/page-header'
import { Badge, StatusBadge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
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
import { Select } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, mensagemErro, type Registro, type RegraDiagnostico, type Severidade } from '@/lib/api'
import { rotulo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

function valorComoTexto(valor: unknown): string {
  if (typeof valor === 'string') return valor
  if (typeof valor === 'number' || typeof valor === 'boolean') return String(valor)
  return ''
}

function jsonTexto(valor: unknown): string {
  if (valor === null || valor === undefined) return '{}'
  try {
    return JSON.stringify(valor, null, 2)
  } catch {
    return '{}'
  }
}

export function Configuracoes() {
  const configuracoes = useResource(() => api.configuracoes(), [])
  const regras = useResource(() => api.regras(), [])

  const [valores, setValores] = useState<Registro>({})
  const [salvandoConfig, setSalvandoConfig] = useState(false)
  const [salvoConfig, setSalvoConfig] = useState(false)
  const [erroConfig, setErroConfig] = useState<string | null>(null)

  const [regraSelecionada, setRegraSelecionada] = useState<RegraDiagnostico | null>(null)
  const [parametrosTexto, setParametrosTexto] = useState('{}')
  const [novaSeveridade, setNovaSeveridade] = useState<Severidade>('atencao')
  const [novaAtiva, setNovaAtiva] = useState(true)
  const [salvandoRegra, setSalvandoRegra] = useState(false)
  const [erroRegra, setErroRegra] = useState<string | null>(null)

  useEffect(() => {
    if (configuracoes.data) setValores({ ...configuracoes.data.valores })
  }, [configuracoes.data])

  const dados = configuracoes.data
  const chaves = Object.keys(dados?.valores ?? {}).sort()
  const somenteLeitura = new Set(dados?.somente_leitura ?? [])
  const itensRegras = regras.data?.itens ?? []

  async function salvarConfiguracoes(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setErroConfig(null)
    setSalvoConfig(false)
    setSalvandoConfig(true)
    try {
      const alteracoes: Registro = {}
      chaves.forEach((chave) => {
        if (somenteLeitura.has(chave)) return
        const bruto = valorComoTexto(valores[chave])
        if (bruto === '') return
        const numero = Number(bruto)
        if (!Number.isFinite(numero)) throw new Error(`Valor inválido para “${chave}”.`)
        alteracoes[chave] = numero
      })
      await api.salvarConfiguracoes(alteracoes)
      await configuracoes.recarregar()
      setSalvoConfig(true)
    } catch (erro) {
      setErroConfig(mensagemErro(erro))
    } finally {
      setSalvandoConfig(false)
    }
  }

  function abrirRegra(regra: RegraDiagnostico) {
    setErroRegra(null)
    setRegraSelecionada(regra)
    setParametrosTexto(jsonTexto(regra.parametros ?? {}))
    setNovaSeveridade(regra.severidade ?? 'atencao')
    setNovaAtiva(regra.ativa !== false)
  }

  async function salvarRegra() {
    if (!regraSelecionada) return
    setErroRegra(null)
    setSalvandoRegra(true)
    try {
      const parametros: unknown = JSON.parse(parametrosTexto || '{}')
      if (!parametros || typeof parametros !== 'object' || Array.isArray(parametros)) {
        throw new Error('Use um objeto JSON.')
      }
      await api.salvarRegra(regraSelecionada.codigo, {
        ativa: novaAtiva,
        severidade: novaSeveridade,
        parametros: parametros as Registro,
      })
      setRegraSelecionada(null)
      await regras.recarregar()
    } catch (erro) {
      setErroRegra(erro instanceof SyntaxError ? 'Parâmetros inválidos. Use um objeto JSON.' : mensagemErro(erro))
    } finally {
      setSalvandoRegra(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Configurações"
        descricao="Limites de diagnóstico, retenção e regras do motor de alertas"
        acoes={
          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setSalvoConfig(false)
              void Promise.all([configuracoes.recarregar(), regras.recarregar()])
            }}
          >
            <RefreshCw /> Atualizar
          </Button>
        }
      />

      {erroConfig ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {erroConfig}
        </div>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <SlidersHorizontal className="h-5 w-5" />
            Parâmetros gerais
          </CardTitle>
          <CardDescription>Altere os limites usados pelo motor de diagnóstico e pela rotina de retenção.</CardDescription>
        </CardHeader>
        <CardContent>
          {configuracoes.loading && !dados ? (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
              {Array.from({ length: 9 }).map((_, indice) => <Skeleton key={indice} className="h-16" />)}
            </div>
          ) : (
            <form onSubmit={(evento) => void salvarConfiguracoes(evento)} className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {chaves.map((chave) => {
                  const somenteLeituraChave = somenteLeitura.has(chave)
                  const descricao = dados?.descricoes?.[chave] ?? chave.replaceAll('_', ' ')
                  return (
                    <div key={chave} className="space-y-2">
                      <Label htmlFor={`config-${chave}`}>{descricao}</Label>
                      <Input
                        id={`config-${chave}`}
                        type="number"
                        min={0}
                        step="any"
                        disabled={somenteLeituraChave}
                        value={valorComoTexto(valores[chave])}
                        onChange={(evento) => setValores((anterior) => ({ ...anterior, [chave]: evento.target.value }))}
                      />
                      <p className="flex items-center gap-1 text-xs text-muted-foreground">
                        <code>{chave}</code>
                        {somenteLeituraChave ? <Badge variant="secondary">Somente leitura</Badge> : null}
                      </p>
                    </div>
                  )
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/60 pt-4">
                <div className="text-sm">
                  {salvoConfig ? (
                    <span className="flex items-center gap-1 text-emerald-600 dark:text-emerald-400">
                      <Check className="h-4 w-4" /> Salvo
                    </span>
                  ) : (
                    <span className="text-muted-foreground">Chaves e valores conforme retornados pela API.</span>
                  )}
                </div>
                <Button type="submit" disabled={salvandoConfig || chaves.length === 0}>
                  <Save />
                  {salvandoConfig ? 'Salvando...' : 'Salvar configurações'}
                </Button>
              </div>
            </form>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Valores atuais (bruto)</CardTitle>
          <CardDescription>Visualização dos valores persistidos no servidor.</CardDescription>
        </CardHeader>
        <CardContent>
          <pre className="max-h-72 overflow-auto rounded-md bg-muted p-3 text-xs">
            {jsonTexto(dados?.valores ?? {})}
          </pre>
        </CardContent>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader>
          <CardTitle>Regras de diagnóstico</CardTitle>
          <CardDescription>Severidade, situação e parâmetros de cada regra.</CardDescription>
        </CardHeader>
        <CardContent>
          {regras.loading && itensRegras.length === 0 ? (
            <Skeleton className="h-40 w-full" />
          ) : itensRegras.length === 0 ? (
            <EmptyState titulo="Nenhuma regra disponível." />
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Regra</TableHead>
                  <TableHead>Categoria</TableHead>
                  <TableHead>Severidade</TableHead>
                  <TableHead>Ativa</TableHead>
                  <TableHead className="text-right">Ações</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {itensRegras.map((regra) => (
                  <TableRow key={regra.codigo}>
                    <TableCell className="max-w-md">
                      <p className="font-medium">{texto(regra.titulo, regra.codigo)}</p>
                      <p className="truncate text-xs text-muted-foreground">{texto(regra.descricao_template)}</p>
                    </TableCell>
                    <TableCell>{texto(regra.categoria)}</TableCell>
                    <TableCell><StatusBadge status={regra.severidade} /></TableCell>
                    <TableCell><StatusBadge status={regra.ativa ? 'ativo' : 'inativo'} /></TableCell>
                    <TableCell className="text-right">
                      <Button variant="link" size="sm" onClick={() => abrirRegra(regra)}>Editar</Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Dialog open={regraSelecionada !== null} onOpenChange={(aberto) => !aberto && setRegraSelecionada(null)}>
        <DialogContent className="max-w-xl">
          <DialogHeader>
            <DialogTitle>Editar regra {regraSelecionada?.codigo ?? ''}</DialogTitle>
            <DialogDescription>
              {texto(regraSelecionada?.titulo, 'Ajuste severidade, situação e parâmetros.')}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            {erroRegra ? (
              <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
                {erroRegra}
              </div>
            ) : null}
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="severidade-regra">Severidade</Label>
                <Select
                  id="severidade-regra"
                  value={novaSeveridade}
                  onChange={(evento) => setNovaSeveridade(evento.target.value as Severidade)}
                >
                  <option value="info">{rotulo('info')}</option>
                  <option value="atencao">{rotulo('atencao')}</option>
                  <option value="critico">{rotulo('critico')}</option>
                </Select>
              </div>
              <div className="flex items-end">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    className="h-4 w-4 accent-[var(--primary)]"
                    checked={novaAtiva}
                    onChange={(evento) => setNovaAtiva(evento.target.checked)}
                  />
                  Regra ativa
                </label>
              </div>
            </div>
            <div className="space-y-2">
              <Label htmlFor="parametros-regra">Parâmetros (JSON)</Label>
              <textarea
                id="parametros-regra"
                className="flex min-h-40 w-full rounded-md border border-input bg-background px-3 py-2 font-mono text-xs shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                value={parametrosTexto}
                onChange={(evento) => setParametrosTexto(evento.target.value)}
              />
              <p className="text-xs text-muted-foreground">Use um objeto JSON.</p>
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRegraSelecionada(null)}>Cancelar</Button>
            <Button onClick={() => void salvarRegra()} disabled={salvandoRegra}>
              {salvandoRegra ? 'Salvando...' : 'Salvar'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
