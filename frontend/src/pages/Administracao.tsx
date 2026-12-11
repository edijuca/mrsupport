import {
  Check,
  Copy,
  KeyRound,
  RefreshCw,
  Search,
  ShieldCheck,
  Trash2,
  UserPlus,
  Users,
} from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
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
import {
  api,
  mensagemErro,
  type Perfil,
  type Registro,
  type TokenInstalacao,
  type Usuario,
} from '@/lib/api'
import { dataHora, inteiro, rotulo, texto } from '@/lib/format'
import { useResource } from '@/lib/useResource'

interface FormularioUsuario {
  nome: string
  login: string
  email: string
  senha: string
  perfil: Perfil
  ativo: boolean
}

const USUARIO_VAZIO: FormularioUsuario = {
  nome: '',
  login: '',
  email: '',
  senha: '',
  perfil: 'tecnico',
  ativo: true,
}

function jsonTexto(valor: unknown): string {
  if (valor === null || valor === undefined) return '—'
  try {
    return JSON.stringify(valor, null, 2)
  } catch {
    return String(valor)
  }
}

function Secao({ titulo, acoes, children }: { titulo: string; acoes?: ReactNode; children: ReactNode }) {
  return (
    <Card className="overflow-hidden">
      <CardHeader className="flex flex-row items-center justify-between space-y-0">
        <CardTitle>{titulo}</CardTitle>
        {acoes}
      </CardHeader>
      {children}
    </Card>
  )
}

export function Administracao() {
  const [aba, setAba] = useState('usuarios')
  const [erro, setErro] = useState<string | null>(null)

  const usuarios = useResource(() => api.usuarios(), [])
  const clientes = useResource(() => api.clientes(true).then((resposta) => resposta.itens), [])
  const tokens = useResource(() => api.tokensInstalacao(), [])
  const agentes = useResource(() => api.agentes(), [])

  const [dialogoUsuario, setDialogoUsuario] = useState(false)
  const [editandoUsuario, setEditandoUsuario] = useState<Usuario | null>(null)
  const [formularioUsuario, setFormularioUsuario] = useState<FormularioUsuario>(USUARIO_VAZIO)
  const [salvandoUsuario, setSalvandoUsuario] = useState(false)

  const [dialogoToken, setDialogoToken] = useState(false)
  const [clienteToken, setClienteToken] = useState('')
  const [descricaoToken, setDescricaoToken] = useState('')
  const [validadeToken, setValidadeToken] = useState(168)
  const [tokenGerado, setTokenGerado] = useState<TokenInstalacao | null>(null)
  const [gerandoToken, setGerandoToken] = useState(false)
  const [copiado, setCopiado] = useState(false)
  const [revogarToken, setRevogarToken] = useState<TokenInstalacao | null>(null)
  const [revogarAgente, setRevogarAgente] = useState<number | null>(null)
  const [processando, setProcessando] = useState(false)

  const [acaoFiltro, setAcaoFiltro] = useState('')
  const [usuarioFiltro, setUsuarioFiltro] = useState('')
  const [deFiltro, setDeFiltro] = useState('')
  const [ateFiltro, setAteFiltro] = useState('')
  const [filtros, setFiltros] = useState({ acao: '', usuario_id: '', de: '', ate: '' })
  const [paginaAuditoria, setPaginaAuditoria] = useState(1)
  const [detalheAuditoria, setDetalheAuditoria] = useState<unknown>(null)
  const auditoria = useResource(
    () =>
      api.auditoria({
        acao: filtros.acao || undefined,
        usuario_id: filtros.usuario_id ? Number(filtros.usuario_id) : undefined,
        de: filtros.de ? `${filtros.de}T00:00:00Z` : undefined,
        ate: filtros.ate ? `${filtros.ate}T23:59:59Z` : undefined,
        pagina: paginaAuditoria,
        por_pagina: 50,
      }),
    [filtros, paginaAuditoria],
  )

  function abrirNovoUsuario() {
    setErro(null)
    setEditandoUsuario(null)
    setFormularioUsuario(USUARIO_VAZIO)
    setDialogoUsuario(true)
  }

  function abrirEdicaoUsuario(usuario: Usuario) {
    setErro(null)
    setEditandoUsuario(usuario)
    setFormularioUsuario({
      nome: usuario.nome ?? '',
      login: usuario.login ?? '',
      email: usuario.email ?? '',
      senha: '',
      perfil: usuario.perfil ?? 'tecnico',
      ativo: usuario.ativo !== false,
    })
    setDialogoUsuario(true)
  }

  async function salvarUsuario(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setErro(null)
    setSalvandoUsuario(true)
    try {
      if (editandoUsuario) {
        await api.salvarUsuario(editandoUsuario.id, {
          nome: formularioUsuario.nome,
          email: formularioUsuario.email || null,
          perfil: formularioUsuario.perfil,
          ativo: formularioUsuario.ativo,
        })
      } else {
        if (!formularioUsuario.nome.trim() || !formularioUsuario.login.trim() || !formularioUsuario.senha) {
          throw new Error('Preencha nome, login e senha obrigatórios.')
        }
        await api.criarUsuario({
          nome: formularioUsuario.nome,
          login: formularioUsuario.login,
          email: formularioUsuario.email || null,
          senha: formularioUsuario.senha,
          perfil: formularioUsuario.perfil,
        } satisfies Registro)
      }
      setDialogoUsuario(false)
      await usuarios.recarregar()
    } catch (erroSalvar) {
      setErro(mensagemErro(erroSalvar))
    } finally {
      setSalvandoUsuario(false)
    }
  }

  function abrirGeracaoToken() {
    setErro(null)
    setClienteToken('')
    setDescricaoToken('')
    setValidadeToken(168)
    setTokenGerado(null)
    setCopiado(false)
    setDialogoToken(true)
  }

  async function gerarToken(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault()
    setErro(null)
    setGerandoToken(true)
    try {
      if (!clienteToken) throw new Error('Selecione um cliente.')
      setTokenGerado(
        await api.criarTokenInstalacao({
          cliente_id: Number(clienteToken),
          descricao: descricaoToken || null,
          validade_horas: validadeToken,
        }),
      )
      await tokens.recarregar()
    } catch (erroGerar) {
      setErro(mensagemErro(erroGerar))
    } finally {
      setGerandoToken(false)
    }
  }

  async function copiarToken() {
    if (!tokenGerado?.token) return
    try {
      await navigator.clipboard.writeText(tokenGerado.token)
      setCopiado(true)
    } catch {
      setErro('Não foi possível copiar o token. Copie manualmente.')
    }
  }

  async function confirmarRevogacaoToken() {
    if (!revogarToken) return
    setErro(null)
    setProcessando(true)
    try {
      await api.revogarTokenInstalacao(revogarToken.id)
      setRevogarToken(null)
      await tokens.recarregar()
    } catch (erroRevogar) {
      setErro(mensagemErro(erroRevogar))
    } finally {
      setProcessando(false)
    }
  }

  async function confirmarRevogacaoAgente() {
    if (revogarAgente === null) return
    setErro(null)
    setProcessando(true)
    try {
      await api.revogarAgente(revogarAgente)
      setRevogarAgente(null)
      await agentes.recarregar()
    } catch (erroRevogar) {
      setErro(mensagemErro(erroRevogar))
    } finally {
      setProcessando(false)
    }
  }

  async function atualizarTudo() {
    await Promise.all([
      usuarios.recarregar(),
      tokens.recarregar(),
      agentes.recarregar(),
      auditoria.recarregar(),
    ])
  }

  const itensUsuarios = usuarios.data?.itens ?? []
  const itensTokens = tokens.data?.itens ?? []
  const itensAgentes = agentes.data?.itens ?? []
  const itensAuditoria = auditoria.data?.itens ?? []

  return (
    <div className="space-y-6">
      <PageHeader
        titulo="Administração"
        descricao="Usuários, tokens de instalação, agentes e trilha de auditoria"
        acoes={
          <Button variant="outline" size="sm" onClick={() => void atualizarTudo()}>
            <RefreshCw /> Atualizar
          </Button>
        }
      />

      {erro ? (
        <div role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {erro}
        </div>
      ) : null}

      <Tabs value={aba} onValueChange={setAba}>
        <TabsList>
          <TabsTrigger value="usuarios">Usuários</TabsTrigger>
          <TabsTrigger value="tokens">Tokens de instalação</TabsTrigger>
          <TabsTrigger value="agentes">Agentes</TabsTrigger>
          <TabsTrigger value="auditoria">Auditoria</TabsTrigger>
        </TabsList>

        <TabsContent value="usuarios">
          <Secao
            titulo="Usuários"
            acoes={
              <Button size="sm" onClick={abrirNovoUsuario}>
                <UserPlus /> Novo usuário
              </Button>
            }
          >
            <CardContent className="pt-0 text-sm text-muted-foreground">
              Gerencie o acesso ao painel Mr.Support.
            </CardContent>
            {usuarios.loading && itensUsuarios.length === 0 ? (
              <CardContent className="space-y-3">
                {Array.from({ length: 5 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
              </CardContent>
            ) : itensUsuarios.length === 0 ? (
              <EmptyState icone={<Users className="h-8 w-8" />} titulo="Nenhum usuário encontrado." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Nome</TableHead>
                    <TableHead>Login</TableHead>
                    <TableHead>E-mail</TableHead>
                    <TableHead>Perfil</TableHead>
                    <TableHead>Situação</TableHead>
                    <TableHead>Último acesso</TableHead>
                    <TableHead className="text-right">Ações</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {itensUsuarios.map((usuario) => (
                    <TableRow key={usuario.id}>
                      <TableCell className="font-medium">{texto(usuario.nome)}</TableCell>
                      <TableCell>{texto(usuario.login)}</TableCell>
                      <TableCell>{texto(usuario.email)}</TableCell>
                      <TableCell><Badge variant="outline">{rotulo(usuario.perfil)}</Badge></TableCell>
                      <TableCell><StatusBadge status={usuario.ativo ? 'ativo' : 'inativo'} /></TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(usuario.ultimo_acesso)}</TableCell>
                      <TableCell className="text-right">
                        <Button variant="link" size="sm" onClick={() => abrirEdicaoUsuario(usuario)}>Editar</Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Secao>
        </TabsContent>

        <TabsContent value="tokens">
          <Secao
            titulo="Tokens de instalação"
            acoes={
              <Button size="sm" onClick={abrirGeracaoToken}>
                <KeyRound /> Gerar token
              </Button>
            }
          >
            <CardContent className="pt-0 text-sm text-muted-foreground">
              O token permitirá o enroll de um novo agente Windows.
            </CardContent>
            {tokens.loading && itensTokens.length === 0 ? (
              <CardContent className="space-y-3">
                {Array.from({ length: 5 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
              </CardContent>
            ) : itensTokens.length === 0 ? (
              <EmptyState titulo="Nenhum token gerado." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Cliente</TableHead>
                    <TableHead>Descrição</TableHead>
                    <TableHead>Prefixo</TableHead>
                    <TableHead>Criação</TableHead>
                    <TableHead>Expiração</TableHead>
                    <TableHead>Situação</TableHead>
                    <TableHead className="text-right">Ações</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {itensTokens.map((token) => (
                    <TableRow key={token.id}>
                      <TableCell>
                        {texto(clientes.data?.find((cliente) => cliente.id === token.cliente_id)?.nome)}
                      </TableCell>
                      <TableCell className="max-w-xs truncate">{texto(token.descricao)}</TableCell>
                      <TableCell><code className="text-xs">{texto(token.prefixo)}</code></TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(token.criado_em)}</TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(token.expira_em)}</TableCell>
                      <TableCell><StatusBadge status={token.valido ? 'ativo' : 'inativo'} /></TableCell>
                      <TableCell className="text-right">
                        <Button
                          variant="link"
                          size="sm"
                          disabled={token.revogado_em !== null && token.revogado_em !== undefined}
                          onClick={() => { setErro(null); setRevogarToken(token) }}
                        >
                          Revogar token
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Secao>
        </TabsContent>

        <TabsContent value="agentes">
          <Secao titulo="Agentes">
            <CardContent className="pt-0 text-sm text-muted-foreground">
              Agentes Windows que já se comunicaram com o servidor.
            </CardContent>
            {agentes.loading && itensAgentes.length === 0 ? (
              <CardContent className="space-y-3">
                {Array.from({ length: 5 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
              </CardContent>
            ) : itensAgentes.length === 0 ? (
              <EmptyState titulo="Nenhum agente registrado." />
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>ID</TableHead>
                    <TableHead>Computador</TableHead>
                    <TableHead>Prefixo do token</TableHead>
                    <TableHead>Versão</TableHead>
                    <TableHead>Criação</TableHead>
                    <TableHead>Última comunicação</TableHead>
                    <TableHead>Situação</TableHead>
                    <TableHead className="text-right">Ações</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {itensAgentes.map((agente) => (
                    <TableRow key={agente.id}>
                      <TableCell>#{inteiro(agente.id)}</TableCell>
                      <TableCell>{agente.computador_id ? `#${inteiro(agente.computador_id)}` : '—'}</TableCell>
                      <TableCell><code className="text-xs">{texto(agente.token_prefixo)}</code></TableCell>
                      <TableCell>{texto(agente.versao)}</TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(agente.criado_em)}</TableCell>
                      <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(agente.ultima_comunicacao)}</TableCell>
                      <TableCell><StatusBadge status={agente.ativo ? 'ativo' : 'inativo'} /></TableCell>
                      <TableCell className="text-right">
                        <Button
                          variant="link"
                          size="sm"
                          disabled={agente.ativo === false}
                          onClick={() => { setErro(null); setRevogarAgente(agente.id) }}
                        >
                          Revogar agente
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </Secao>
        </TabsContent>

        <TabsContent value="auditoria">
          <Card>
            <CardHeader><CardTitle>Auditoria</CardTitle></CardHeader>
            <CardContent>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
                <div className="space-y-2">
                  <Label htmlFor="filtro-acao">Filtrar ação</Label>
                  <Input
                    id="filtro-acao"
                    placeholder="Ex.: USUARIO_CRIADO"
                    value={acaoFiltro}
                    onChange={(evento) => setAcaoFiltro(evento.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="filtro-usuario-auditoria">ID do usuário</Label>
                  <Input
                    id="filtro-usuario-auditoria"
                    type="number"
                    min={1}
                    placeholder="Todos"
                    value={usuarioFiltro}
                    onChange={(evento) => setUsuarioFiltro(evento.target.value)}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="de-auditoria">Data inicial</Label>
                  <Input id="de-auditoria" type="date" value={deFiltro} onChange={(evento) => setDeFiltro(evento.target.value)} />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="ate-auditoria">Data final</Label>
                  <Input id="ate-auditoria" type="date" value={ateFiltro} onChange={(evento) => setAteFiltro(evento.target.value)} />
                </div>
                <div className="flex items-end gap-2">
                  <Button
                    className="flex-1"
                    onClick={() => {
                      setPaginaAuditoria(1)
                      setFiltros({ acao: acaoFiltro, usuario_id: usuarioFiltro, de: deFiltro, ate: ateFiltro })
                    }}
                  >
                    <Search /> Filtrar
                  </Button>
                  <Button
                    variant="outline"
                    aria-label="Limpar filtros"
                    onClick={() => {
                      setAcaoFiltro('')
                      setUsuarioFiltro('')
                      setDeFiltro('')
                      setAteFiltro('')
                      setPaginaAuditoria(1)
                      setFiltros({ acao: '', usuario_id: '', de: '', ate: '' })
                    }}
                  >
                    Limpar
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>

          <Card className="overflow-hidden">
            {auditoria.loading && itensAuditoria.length === 0 ? (
              <CardContent className="space-y-3">
                {Array.from({ length: 6 }).map((_, indice) => <Skeleton key={indice} className="h-10 w-full" />)}
              </CardContent>
            ) : itensAuditoria.length === 0 ? (
              <EmptyState titulo="Nenhum registro de auditoria encontrado." />
            ) : (
              <>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Quando</TableHead>
                      <TableHead>Ação</TableHead>
                      <TableHead>Usuário</TableHead>
                      <TableHead>Alvo</TableHead>
                      <TableHead>IP</TableHead>
                      <TableHead className="text-right">Ações</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {itensAuditoria.map((registro) => (
                      <TableRow key={registro.id}>
                        <TableCell className="whitespace-nowrap text-muted-foreground">{dataHora(registro.criado_em)}</TableCell>
                        <TableCell><Badge variant="outline">{texto(registro.acao)}</Badge></TableCell>
                        <TableCell>{registro.usuario_id ? `#${inteiro(registro.usuario_id)}` : '—'}</TableCell>
                        <TableCell>
                          {texto(registro.alvo_tipo)}
                          {registro.alvo_id !== null && registro.alvo_id !== undefined ? ` #${registro.alvo_id}` : ''}
                        </TableCell>
                        <TableCell>{texto(registro.ip)}</TableCell>
                        <TableCell className="text-right">
                          <Button variant="link" size="sm" onClick={() => setDetalheAuditoria(registro.detalhes)}>
                            Detalhes
                          </Button>
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                <Pagination
                  pagina={auditoria.data?.pagina ?? paginaAuditoria}
                  paginas={auditoria.data?.paginas ?? 1}
                  total={auditoria.data?.total}
                  porPagina={auditoria.data?.por_pagina}
                  aoMudar={setPaginaAuditoria}
                />
              </>
            )}
          </Card>
        </TabsContent>
      </Tabs>

      <Dialog open={dialogoUsuario} onOpenChange={setDialogoUsuario}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editandoUsuario ? 'Editar usuário' : 'Novo usuário'}</DialogTitle>
            <DialogDescription>
              {editandoUsuario ? 'Altere os dados de acesso e o perfil.' : 'Cadastre um novo usuário no painel.'}
            </DialogDescription>
          </DialogHeader>
          <form onSubmit={(evento) => void salvarUsuario(evento)} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-2">
                <Label htmlFor="nome-usuario">Nome</Label>
                <Input
                  id="nome-usuario"
                  required
                  value={formularioUsuario.nome}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, nome: evento.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="login-usuario">Login</Label>
                <Input
                  id="login-usuario"
                  required={!editandoUsuario}
                  disabled={editandoUsuario !== null}
                  value={formularioUsuario.login}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, login: evento.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="email-usuario">E-mail</Label>
                <Input
                  id="email-usuario"
                  type="email"
                  value={formularioUsuario.email}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, email: evento.target.value })}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="perfil-usuario">Perfil</Label>
                <Select
                  id="perfil-usuario"
                  value={formularioUsuario.perfil}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, perfil: evento.target.value as Perfil })}
                >
                  <option value="admin">Administrador</option>
                  <option value="tecnico">Técnico</option>
                  <option value="visualizador">Visualizador</option>
                </Select>
              </div>
              <div className="space-y-2 sm:col-span-2">
                <Label htmlFor="senha-usuario">
                  {editandoUsuario ? 'Nova senha (opcional)' : 'Senha'}
                </Label>
                <Input
                  id="senha-usuario"
                  type="password"
                  required={!editandoUsuario}
                  autoComplete="new-password"
                  placeholder={editandoUsuario ? 'Deixe em branco para manter a atual' : undefined}
                  value={formularioUsuario.senha}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, senha: evento.target.value })}
                />
              </div>
            </div>
            {editandoUsuario ? (
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-[var(--primary)]"
                  checked={formularioUsuario.ativo}
                  onChange={(evento) => setFormularioUsuario({ ...formularioUsuario, ativo: evento.target.checked })}
                />
                Usuário ativo
              </label>
            ) : null}
            <DialogFooter>
              <Button type="button" variant="outline" onClick={() => setDialogoUsuario(false)}>Cancelar</Button>
              <Button type="submit" disabled={salvandoUsuario}>
                {salvandoUsuario ? 'Salvando...' : 'Salvar'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog
        open={dialogoToken}
        onOpenChange={(aberto) => {
          if (!aberto) setDialogoToken(false)
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Gerar token de instalação</DialogTitle>
            <DialogDescription>O token será mostrado uma única vez após a criação.</DialogDescription>
          </DialogHeader>
          {tokenGerado ? (
            <div className="space-y-4">
              <div className="flex items-center gap-2 text-sm font-medium text-emerald-600 dark:text-emerald-400">
                <ShieldCheck className="h-4 w-4" /> Token gerado
              </div>
              <code className="block max-h-32 overflow-auto break-all rounded-md bg-muted p-3 text-xs">
                {texto(tokenGerado.token)}
              </code>
              <p className="text-sm text-muted-foreground">
                {texto(tokenGerado.aviso, 'Copie agora: este valor não será exibido novamente.')}
              </p>
              {tokenGerado.expira_em ? (
                <p className="text-sm">Expira em {dataHora(tokenGerado.expira_em)}</p>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <Button variant="outline" onClick={() => void copiarToken()}>
                  {copiado ? <Check /> : <Copy />}
                  {copiado ? 'Copiado!' : 'Copiar token'}
                </Button>
              </div>
              <DialogFooter>
                <Button onClick={() => setDialogoToken(false)}>Entendi</Button>
              </DialogFooter>
            </div>
          ) : (
            <form onSubmit={(evento) => void gerarToken(evento)} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="cliente-token">Cliente</Label>
                <Select id="cliente-token" required value={clienteToken} onChange={(evento) => setClienteToken(evento.target.value)}>
                  <option value="">Selecione um cliente</option>
                  {clientes.data?.map((cliente) => (
                    <option key={cliente.id} value={cliente.id}>{cliente.nome}</option>
                  ))}
                </Select>
              </div>
              <div className="space-y-2">
                <Label htmlFor="descricao-token">Descrição</Label>
                <Input
                  id="descricao-token"
                  value={descricaoToken}
                  onChange={(evento) => setDescricaoToken(evento.target.value)}
                  placeholder="Ex.: Instalação na filial Norte"
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="validade-token">Validade (horas)</Label>
                <Input
                  id="validade-token"
                  type="number"
                  min={1}
                  max={8760}
                  required
                  value={validadeToken}
                  onChange={(evento) => setValidadeToken(Number(evento.target.value))}
                />
              </div>
              <DialogFooter>
                <Button type="button" variant="outline" onClick={() => setDialogoToken(false)}>Cancelar</Button>
                <Button type="submit" disabled={gerandoToken}>
                  {gerandoToken ? 'Gerando...' : 'Gerar token'}
                </Button>
              </DialogFooter>
            </form>
          )}
        </DialogContent>
      </Dialog>

      <Dialog open={revogarToken !== null} onOpenChange={(aberto) => !aberto && setRevogarToken(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Revogar token</DialogTitle>
            <DialogDescription>
              Confirma a revogação? O token deixará de aceitar novos agentes imediatamente.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRevogarToken(null)}>Cancelar</Button>
            <Button variant="destructive" disabled={processando} onClick={() => void confirmarRevogacaoToken()}>
              {processando ? 'Revogando...' : 'Revogar token'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={revogarAgente !== null} onOpenChange={(aberto) => !aberto && setRevogarAgente(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Revogar agente</DialogTitle>
            <DialogDescription>
              Confirma a revogação do agente #{revogarAgente ?? ''}? Ele não poderá se comunicar até ser reinstalado.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRevogarAgente(null)}>Cancelar</Button>
            <Button variant="destructive" disabled={processando} onClick={() => void confirmarRevogacaoAgente()}>
              {processando ? 'Revogando...' : 'Revogar agente'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={detalheAuditoria !== null} onOpenChange={(aberto) => !aberto && setDetalheAuditoria(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Detalhes da auditoria</DialogTitle>
            <DialogDescription>Registro de alteração</DialogDescription>
          </DialogHeader>
          <pre className="max-h-72 overflow-auto rounded-md bg-muted p-3 text-xs">{jsonTexto(detalheAuditoria)}</pre>
          <DialogFooter>
            <Button onClick={() => setDetalheAuditoria(null)}>Fechar</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}
