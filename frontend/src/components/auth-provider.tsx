import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, removerToken, setToken, verificarSessao, type Usuario } from '@/lib/api'

interface AuthContextValue {
  usuario: Usuario | null
  carregando: boolean
  entrar: (login: string, senha: string) => Promise<void>
  sair: () => Promise<void>
  recarregar: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

const TEMPO_VERIFICACAO_TOKEN = 5 * 60 * 1000 // 5 minutos

function log(...args: unknown[]) {
  if (typeof window !== 'undefined') {
    console.log('[AuthProvider]', new Date().toISOString(), ...args)
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [usuario, setUsuario] = useState<Usuario | null>(null)
  const [carregando, setCarregando] = useState(true)
  const intervaloRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const recarregandoRef = useRef(false)
  const handlingUnauthorizedRef = useRef(false)

  const recarregar = useCallback(async () => {
    if (recarregandoRef.current) {
      log('recarregar: já em andamento, ignorando')
      return
    }
    recarregandoRef.current = true
    setCarregando(true)
    log('recarregar: iniciando')
    try {
      const user = await api.me()
      log('recarregar: sucesso', user)
      setUsuario(user)
    } catch (err) {
      log('recarregar: falhou', err)
      removerToken()
      setUsuario(null)
    } finally {
      setCarregando(false)
      recarregandoRef.current = false
    }
  }, [])

  // Verificação periódica do token (evita sessão expirada sem o usuário perceber)
  useEffect(() => {
    log('useEffect: inicializando, recarregar inicial')
    void recarregar()
    intervaloRef.current = setInterval(() => {
      log('useEffect: verificação periódica')
      void recarregar()
    }, TEMPO_VERIFICACAO_TOKEN)
    return () => {
      if (intervaloRef.current) clearInterval(intervaloRef.current)
    }
  }, [recarregar])

  // Listener para 401 de outras chamadas de API
  useEffect(() => {
    const handleUnauthorized = () => {
      // Debounce: ignora se já está processando um unauthorized
      if (handlingUnauthorizedRef.current) {
        log('handleUnauthorized: já processando, ignorando')
        return
      }
      handlingUnauthorizedRef.current = true
      log('handleUnauthorized: verificando sessão via /auth/me')
      // Verifica se a sessão ainda é válida antes de deslogar. Um 401
      // transitório em uma requisição específica não deve encerrar a sessão.
      verificarSessao()
        .then((resultado) => {
          if (resultado === undefined) return
          if (resultado) {
            log('handleUnauthorized: sessão válida, mantendo usuário')
            setUsuario(resultado)
          } else {
            log('handleUnauthorized: sessão inválida, limpando')
            removerToken()
            setUsuario(null)
          }
        })
        .catch((erro) => {
          log('handleUnauthorized: erro ao verificar sessão', erro)
        })
        .finally(() => {
          setTimeout(() => { handlingUnauthorizedRef.current = false }, 1000)
        })
    }
    window.addEventListener('mrsupport:unauthorized', handleUnauthorized)
    return () => window.removeEventListener('mrsupport:unauthorized', handleUnauthorized)
  }, [usuario])

  const entrar = useCallback(async (login: string, senha: string) => {
    log('entrar: tentando login', login)
    const resposta = await api.login({ login, senha })
    log('entrar: sucesso', resposta.usuario)
    setToken(resposta.access_token)
    setUsuario(resposta.usuario)
  }, [])

  const sair = useCallback(async () => {
    log('sair: iniciando')
    try {
      await api.logout()
    } finally {
      removerToken()
      setUsuario(null)
    }
    log('sair: concluído')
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