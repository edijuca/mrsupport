import { Building2, Pencil, Plus, RefreshCw, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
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
import { Skeleton } from '@/components/ui/skeleton'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { api, mensagemErro, type Cliente } from '@/lib/api'
import { dataCurta, inteiro, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

interface FormularioCliente {
  nome: string
  descricao: string
  ativo: boolean
}

const FORMULARIO_VAZIO: FormularioCliente = { nome: '', descricao: '', ativo: true }

export function Clientes() {
  const clientes = useResource(() => api.clientes(true), [])
  const [dialogo, setDialogo] = useState(false)
  const [editando, setEditando] = useState<Cliente | null>(null)
  const [formulario, setFormulario] = useState<FormularioCliente>(FORMULARIO_VAZIO)
  const [inativar, setInativar] = useState<Cliente | null>(null)
  const [salvando, setSalvando] = useState(false)
  const [erro, setErro] = useState<string | null>(null)

  useEffect(() => {
    if (!clientes.data) return
  }, [clientes.data])

  const itens = clientes.data?.itens ?? []

  function abrirNovo() {
    setErro(null)
    setEditando(null)
    setFormulario(FORMULARIO_VAZIO)
    setDialogo(true)
  }

  function abrirEdicao(cliente: Cliente) {
    setErro(null)
    setEditando(cliente)
    setFormulario({
      nome: cliente.nome ?? '',
      descricao: cliente.descricao ?? '',
      ativo: cliente.ativo ?? true,
    })
    setDialogo(true)
  }

  async function salvar() {
    setErro(null)
    setSalvando(true)
    try {
      if (editando) {
        await api.salvarCliente(editando.id, {
          nome: formulario.nome,
          descricao: formulario.descricao || null,
          ativo: formulario.ativo,
        })
      } else {
        await api.criarCliente({ nome: formulario.nome, descricao: formulario.descricao || null })
      }
      setDialogo(false)
      await clientes.recarregar()
    } catch (erroSalvar) {
      setErro(mensagemErro(erroSalvar))
    } finally {
      setSalvando(false)
    }
  }

  async function confirmarInativacao() {
    if (!inativar) return
    setErro(null)
    setSalvando(true)
    try {
      await api.inativarCliente(inativar.id)
      setInativar(null)
      await clientes.recarregar()
    } catch (erroInativar) {
      setErro(mensagemErro(erroInativar))
    } finally {
      setSalvando(false)
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Clientes"
        descricao="Cadastro dos clientes e organizações monitoradas"
        acoes={
          <>
            <Button variant="outline" size="sm" onClick={() => void clientes.recarregar()}>
              <RefreshCw /> Atualizar
            </Button>
            <Button size="sm" onClick={abrirNovo}>
              <Plus /> Novo cliente
            </Button>
          </>
        }
      />

      {erro ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{erro}</div>
      ) : null}

      <Card className="overflow-hidden">
        <CardContent className="pt-5 text-sm text-muted-foreground">
          Os dados são usados para agrupar os computadores monitorados.
        </CardContent>
        {clientes.loading && itens.length === 0 ? (
          <CardContent className="space-y-3">
            {Array.from({ length: 5 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
          </CardContent>
        ) : itens.length === 0 ? (
          <EmptyState
            icone={<Building2 className="h-8 w-8" />}
            titulo="Nenhum cliente cadastrado. Use “Novo cliente” para começar."
          />
        ) : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Nome do cliente</TableHead>
                <TableHead>Descrição</TableHead>
                <TableHead className="text-right">Computadores</TableHead>
                <TableHead>Situação</TableHead>
                <TableHead>Criação</TableHead>
                <TableHead className="text-right">Ações</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {itens.map((cliente) => (
                <TableRow key={cliente.id}>
                  <TableCell className="font-medium">{texto(cliente.nome)}</TableCell>
                  <TableCell className="max-w-md truncate text-muted-foreground">{texto(cliente.descricao)}</TableCell>
                  <TableCell className="text-right">{inteiro(cliente.computadores)}</TableCell>
                  <TableCell>
                    <StatusBadge status={cliente.ativo ? 'ativo' : 'inativo'} />
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-muted-foreground">{dataCurta(cliente.criado_em)}</TableCell>
                  <TableCell className="text-right">
                    <div className="flex justify-end gap-1">
                      <Button variant="ghost" size="icon" aria-label={`Editar cliente ${cliente.nome}`} onClick={() => abrirEdicao(cliente)}>
                        <Pencil />
                      </Button>
                      <Button
                        variant="ghost"
                        size="icon"
                        aria-label={`Inativar cliente ${cliente.nome}`}
                        disabled={cliente.ativo === false}
                        onClick={() => { setErro(null); setInativar(cliente) }}
                      >
                        <Trash2 />
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Card>

      <Dialog open={dialogo} onOpenChange={setDialogo}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editando ? 'Editar cliente' : 'Novo cliente'}</DialogTitle>
            <DialogDescription>
              {editando ? 'Informações adicionais do cliente.' : 'Cadastre uma nova organização monitorada.'}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="nome-cliente">Nome do cliente</Label>
              <Input
                id="nome-cliente"
                required
                value={formulario.nome}
                onChange={(evento) => setFormulario({ ...formulario, nome: evento.target.value })}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="descricao-cliente">Descrição</Label>
              <textarea
                id="descricao-cliente"
                className="flex min-h-20 w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                value={formulario.descricao}
                onChange={(evento) => setFormulario({ ...formulario, descricao: evento.target.value })}
              />
            </div>
            {editando ? (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="h-4 w-4 rounded border-input"
                  checked={formulario.ativo}
                  onChange={(evento) => setFormulario({ ...formulario, ativo: evento.target.checked })}
                />
                Cliente ativo
              </label>
            ) : null}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setDialogo(false)}>Cancelar</Button>
            <Button onClick={() => void salvar()} disabled={salvando || !formulario.nome.trim()}>
              {salvando ? 'Salvando...' : 'Salvar'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={inativar !== null} onOpenChange={(aberto) => !aberto && setInativar(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Inativar cliente</DialogTitle>
            <DialogDescription>
              Confirma a inativação de “{inativar?.nome ?? ''}”? Os computadores permanecem vinculados.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setInativar(null)}>Cancelar</Button>
            <Button variant="destructive" onClick={() => void confirmarInativacao()} disabled={salvando}>
              {salvando ? 'Inativando...' : 'Inativar cliente'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
