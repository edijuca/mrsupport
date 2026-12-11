import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppShell } from '@/components/app-shell'
import { AuthProvider, useAuth } from '@/components/auth-provider'
import { ThemeProvider } from '@/components/theme-provider'
import { Login } from '@/pages/Login'

const Dashboard = lazy(() => import('@/pages/Dashboard').then((modulo) => ({ default: modulo.Dashboard })))
const Computadores = lazy(() => import('@/pages/Computadores').then((modulo) => ({ default: modulo.Computadores })))
const ComputadorDetalhe = lazy(() =>
  import('@/pages/ComputadorDetalhe').then((modulo) => ({ default: modulo.ComputadorDetalhe })),
)
const Alertas = lazy(() => import('@/pages/Alertas').then((modulo) => ({ default: modulo.Alertas })))
const Inventario = lazy(() => import('@/pages/Inventario').then((modulo) => ({ default: modulo.Inventario })))
const Clientes = lazy(() => import('@/pages/Clientes').then((modulo) => ({ default: modulo.Clientes })))
const Configuracoes = lazy(() =>
  import('@/pages/Configuracoes').then((modulo) => ({ default: modulo.Configuracoes })),
)
const Administracao = lazy(() =>
  import('@/pages/Administracao').then((modulo) => ({ default: modulo.Administracao })),
)

function Carregando({ mensagem }: { mensagem: string }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-background">
      <div className="flex items-center gap-3 text-muted-foreground">
        <span className="h-5 w-5 animate-[spin_1.8s_linear_infinite] rounded-full border-2 border-muted border-t-primary" />
        <span className="text-sm">{mensagem}</span>
      </div>
    </div>
  )
}

function RotaProtegida() {
  const { usuario, carregando } = useAuth()
  if (carregando) return <Carregando mensagem="Carregando Mr.Support..." />
  if (!usuario) return <Navigate to="/login" replace />
  return <AppShell />
}

function RotaLogin() {
  const { usuario, carregando } = useAuth()
  if (carregando) return <Carregando mensagem="Carregando Mr.Support..." />
  if (usuario) return <Navigate to="/" replace />
  return <Login />
}

export function App() {
  return (
    <BrowserRouter>
      <ThemeProvider>
        <AuthProvider>
          <Suspense fallback={<Carregando mensagem="Carregando página..." />}>
            <Routes>
              <Route path="/login" element={<RotaLogin />} />
              <Route element={<RotaProtegida />}>
                <Route index element={<Dashboard />} />
                <Route path="computadores" element={<Computadores />} />
                <Route path="computadores/:id" element={<ComputadorDetalhe />} />
                <Route path="alertas" element={<Alertas />} />
                <Route path="inventario" element={<Inventario />} />
                <Route path="clientes" element={<Clientes />} />
                <Route path="configuracoes" element={<Configuracoes />} />
                <Route path="administracao" element={<Administracao />} />
              </Route>
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </AuthProvider>
      </ThemeProvider>
    </BrowserRouter>
  )
}
