import * as DropdownMenu from '@radix-ui/react-dropdown-menu'
import {
  Bell,
  Boxes,
  ChevronDown,
  Computer,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  ShieldCheck,
  Users,
  User,
  X,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/components/auth-provider'
import { ThemeToggle } from '@/components/theme-toggle'
import { Button } from '@/components/ui/button'
import { rotulo, primeiroNome } from '@/lib/format'
import { cn } from '@/lib/utils'

interface ItemNavegacao {
  to: string
  titulo: string
  icone: LucideIcon
  fim?: boolean
}

const NAVEGACAO: ItemNavegacao[] = [
  { to: '/', titulo: 'Dashboard', icone: LayoutDashboard, fim: true },
  { to: '/computadores', titulo: 'Computadores', icone: Computer },
  { to: '/alertas', titulo: 'Alertas', icone: Bell },
  { to: '/inventario', titulo: 'Inventário', icone: Boxes },
  { to: '/clientes', titulo: 'Clientes', icone: Users },
  { to: '/configuracoes', titulo: 'Configurações', icone: Settings },
  { to: '/administracao', titulo: 'Administração', icone: ShieldCheck },
]

const CHAVE_SIDEBAR = 'mrsupport_sidebar'

export function AppShell() {
  const { usuario, sair } = useAuth()
  const localizacao = useLocation()
  const navegar = useNavigate()
  const [colapsada, setColapsada] = useState(() => {
    if (typeof window === 'undefined') return false
    return window.localStorage.getItem(CHAVE_SIDEBAR) === 'colapsada'
  })
  const [menuAberto, setMenuAberto] = useState(false)

  useEffect(() => {
    window.localStorage.setItem(CHAVE_SIDEBAR, colapsada ? 'colapsada' : 'expandida')
  }, [colapsada])

  useEffect(() => {
    setMenuAberto(false)
  }, [localizacao.pathname])

  const tituloContexto = localizacao.pathname.startsWith('/computadores/')
    ? 'Detalhe do computador'
    : null

  // Workaround: se estamos em rota com parâmetro (/computadores/:id),
  // navegação SPA falha no React Router v7 — forçar reload completo
  const rotaComParametro = localizacao.pathname.match(/^\/computadores\/\d+$/)

  async function handleSair() {
    try {
      await sair()
    } finally {
      navegar('/login', { replace: true })
    }
  }

  function functionItemNavegacao(item: ItemNavegacao, compacta: boolean) {
    const ativo = item.fim
      ? localizacao.pathname === item.to
      : localizacao.pathname.startsWith(item.to)
    const Icone = item.icone

    const handleClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
      if (rotaComParametro) {
        e.preventDefault()
        window.location.href = item.to
      }
    }

    return (
      <Link
        key={item.to}
        to={item.to}
        aria-current={ativo ? 'page' : undefined}
        title={compacta ? item.titulo : undefined}
        className={cn(
          'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
          compacta && 'justify-center px-2',
          ativo
            ? 'bg-primary/10 text-primary'
            : 'text-muted-foreground hover:bg-accent hover:text-foreground',
        )}
        onClick={handleClick}
      >
        <Icone className="h-5 w-5 shrink-0" />
        {!compacta ? <span>{item.titulo}</span> : null}
      </Link>
    )
  }

  function conteudoSidebar(compacta: boolean): ReactNode {
    return (
      <div className="flex h-full flex-col">
        <div className={cn('flex h-16 items-center gap-3 border-b border-border px-4', compacta && 'justify-center px-2')}>
          <ShieldCheck className="h-6 w-6 shrink-0 text-primary" />
          {!compacta ? <span className="truncate text-base font-semibold">Mr.Support</span> : null}
        </div>

        <nav
          aria-label="Navegação principal"
          className={cn('flex-1 space-y-1 overflow-y-auto px-3 py-4', compacta && 'px-2')}
        >
          {NAVEGACAO.map((item) => functionItemNavegacao(item, compacta))}
        </nav>

        <div className="border-t border-border p-3">
          <Button
            type="button"
            variant="ghost"
            size={compacta ? 'icon' : 'sm'}
            className={cn('w-full', !compacta && 'justify-start')}
            onClick={() => setColapsada((atual) => !atual)}
            aria-label={compacta ? 'Expandir menu' : 'Recolher menu'}
            title={compacta ? 'Expandir menu' : 'Recolher menu'}
          >
            <ChevronDown className={cn('transition-transform', compacta && 'rotate-180')} />
            {!compacta ? <span>Recolher menu</span> : null}
          </Button>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-background">
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-40 hidden border-r border-border bg-card transition-all duration-200 lg:block',
          colapsada ? 'w-20' : 'w-64',
        )}
      >
        {conteudoSidebar(colapsada)}
      </aside>

      {menuAberto ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Fechar menu"
            className="absolute inset-0 bg-black/60"
            onClick={() => setMenuAberto(false)}
          />
          <div className="relative flex h-full w-72 flex-col border-r border-border bg-card shadow-xl">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              className="absolute right-3 top-3 z-10"
              aria-label="Fechar menu"
              onClick={() => setMenuAberto(false)}
            >
              <X />
            </Button>
            {conteudoSidebar(false)}
          </div>
        </div>
      ) : null}

      <div className={cn('transition-all duration-200', colapsada ? 'lg:pl-20' : 'lg:pl-64')}>
        <header className="sticky top-0 z-30 flex h-16 items-center gap-2 border-b border-border bg-background/95 px-2 backdrop-blur sm:px-3">
          <Button
            type="button"
            variant="ghost"
            size="icon"
            className="lg:hidden"
            aria-label="Abrir menu"
            onClick={() => setMenuAberto(true)}
          >
            <Menu />
          </Button>

          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">Mr.Support · Central de Diagnóstico e Monitoramento Windows</p>
            {tituloContexto ? <p className="truncate text-xs text-muted-foreground">{tituloContexto}</p> : null}
          </div>

          <ThemeToggle />

          <DropdownMenu.Root>
            <DropdownMenu.Trigger asChild>
              <Button variant="ghost" size="sm" className="gap-2 px-2 sm:px-3">
                <User className="h-4 w-4" />
                <span className="hidden max-w-32 truncate sm:inline">{primeiroNome(usuario?.nome)}</span>
                <ChevronDown className="h-4 w-4" />
              </Button>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content
                align="end"
                sideOffset={6}
                className="z-50 min-w-52 rounded-md border border-border bg-popover p-1 text-popover-foreground shadow-lg"
              >
                <div className="px-2 py-2 text-xs text-muted-foreground">
                  <p className="truncate font-medium text-foreground">{usuario?.nome ?? 'Usuário'}</p>
                  <p className="truncate">{usuario ? rotulo(usuario.perfil) : ''}</p>
                </div>
                <DropdownMenu.Separator className="my-1 h-px bg-border" />
                <DropdownMenu.Item
                  className="flex cursor-pointer items-center gap-2 rounded-sm px-2 py-2 text-sm outline-none focus:bg-accent"
                  onSelect={() => void handleSair()}
                >
                  <LogOut className="h-4 w-4" />
                  Sair
                </DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </header>

        <main className="mx-auto w-full max-w-[1600px] p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}