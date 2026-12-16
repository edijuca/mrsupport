import { useCallback, useEffect, useRef, useState, type DependencyList } from 'react'
import { mensagemErro } from './api'

export interface Recurso<T> {
  data: T | null
  setData: (valor: T | null) => void
  loading: boolean
  error: string | null
  recarregar: () => Promise<T | null>
}

function log(...args: unknown[]) {
  if (typeof window !== 'undefined') {
    console.log('[useResource]', new Date().toISOString(), ...args)
  }
}

export function useResource<T>(carregar: () => Promise<T>, dependencias: DependencyList = []): Recurso<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const carregarRef = useRef(carregar)
  const tentativasRef = useRef(0)
  const mountedRef = useRef(true)
  const MAX_TENTATIVAS = 2
  carregarRef.current = carregar

  // Evita setState em componente desmontado (navegação para outra página)
  useEffect(() => {
    mountedRef.current = true
    return () => {
      mountedRef.current = false
    }
  }, [])

  const recarregar = useCallback(async () => {
    log('recarregar: iniciando')
    setLoading(true)
    setError(null)
    try {
      const resultado = await carregarRef.current()
      if (!mountedRef.current) return null
      log('recarregar: sucesso')
      setData(resultado)
      tentativasRef.current = 0
      return resultado
    } catch (erro) {
      if (!mountedRef.current) return null
      const msg = mensagemErro(erro)
      log('recarregar: erro', erro, msg)
      setError(msg)
      
      // Se for erro 401 (não autorizado), tenta recarregar uma vez após re-autenticação
      const apiError = erro as any
      if (apiError?.status === 401) {
        log('recarregar: erro 401 detectado, tentativas:', tentativasRef.current)
        if (tentativasRef.current < MAX_TENTATIVAS) {
          tentativasRef.current++
          log('recarregar: aguardando 500ms para retry', tentativasRef.current)
          // Aguarda um pouco para o AuthProvider processar o 401 e redirecionar se necessário
          await new Promise(resolve => setTimeout(resolve, 500))
          if (!mountedRef.current) return null
          // Tenta novamente (o token pode ter sido renovado se houver refresh token)
          try {
            const resultado = await carregarRef.current()
            if (!mountedRef.current) return null
            log('recarregar: retry sucesso')
            setData(resultado)
            tentativasRef.current = 0
            return resultado
          } catch (erro2) {
            log('recarregar: retry falhou', erro2)
            if (!mountedRef.current) return null
            setError(mensagemErro(erro2))
            return null
          }
        } else {
          log('recarregar: max tentativas atingido')
        }
      }
      return null
    } finally {
      if (mountedRef.current) setLoading(false)
    }
  }, [])

  useEffect(() => {
    log('useEffect: disparando recarregar inicial')
    void recarregar()
  }, [recarregar, ...dependencias])

  return { data, setData, loading, error, recarregar }
}