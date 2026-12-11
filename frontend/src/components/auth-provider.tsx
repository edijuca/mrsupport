import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, removerToken, setToken, type Usuario } from '@/lib/api'

interface AuthContextValue {
  usuario: Usuario | null
  carregando: boolean
  entrar: (login: string, senha: string) => Promise<void>
  sair: () => Promise<void>
  recarregar: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const TEMPO_VERIFICACAO_TOKEN = 5 * 60 * 1000 // 5 minutos

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [carregando, setCarregando] = useState(true)
  const intervaloRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const recarregandoRef = useRef(false)

  const recarregar = useCallback(async () => {
    if (recarregandoRef.current) return
    recarregandoRef.current = true
    setCarregando(true)
    try {
      setUsuario(await api.me())
    } catch {
      removerToken()
      setUsuario(null)
    } finally {
      setCarregando(false)
      recarregandoRef.current = false
    }
  }, [])

  // Verificação periódica do token (evita sessão expirada sem o usuário perceber)
  useEffect(() => {
    void recarregar()
    intervaloRef.current = setInterval(() => {
      void recarregar()
    }, TEMPO_VERIFICACAO_TOKEN)
    return () => {
      if (intervaloRef.current) clearInterval(intervaloRef.current)
    }
  }, [recarregar])

  // Listener para 401 de outras chamadas de API
  useEffect(() => {
    const handleUnauthorized = () => {
      if (usuario) { // Só limpa se estiver logado
        removerToken()
        setUsuario(null)
      }
    }
    window.addEventListener('mrsupport:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('mrsupport:unauthorized', handleUnauthorized)
  }, [usuario])

  const entrar = useCallback(async (login: string, senha: string) => {
    const resposta = await api.login({ login, senha })
    setToken(resposta.access_token)
    setUsuario(resposta.usuario)
  }, [])

  const sair = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      removerToken()
      setUsuario(null)
    }
  }, [])

  return (
    <AuthContext.Provider value={{ usuario, carregando, entrar, sair, recarregar }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const contexto = useContext(AuthContext)
  if (!contexto) throw new Error('useAuth deve ser usado dentro de AuthProvider')
  return contexto
}