import { useCallback, useEffect, useRef, useState, type DependencyList } from 'react'
import { mensagemErro } from './api'

export interface Recurso<T> {
  data: T | null
  setData: (valor: T | null) => void
  loading: boolean
  error: string | null
  recarregar: () => Promise<T | null>
}

export function useResource<T>(carregar: () => Promise<T>, dependencias: DependencyList = []): Recurso<T> {
  const [data, setData] = useState<T | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const carregarRef = useRef(carregar)
  const tentativasRef = useRef(0)
  const MAX_TENTATIVAS = 2
  carregarRef.current = carregar

  const recarregar = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resultado = await carregarRef.current()
      setData(resultado)
      tentativasRef.current = 0
      return resultado
    } catch (erro) {
      const msg = mensagemErro(erro)
      setError(msg)
      
      // Se for erro 401 (não autorizado), tenta recarregar uma vez após re-autenticação
      if (erro instanceof Error && erro.name === 'ApiError' && (erro as any).status === 401) {
        if (tentativasRef.current < MAX_TENTATIVAS) {
          tentativasRef.current++
          // Aguarda um pouco para o AuthProvider processar o 401 e redirecionar se necessário
          await new Promise(resolve => setTimeout(resolve, 500))
          // Tenta novamente (o token pode ter sido renovado se houver refresh token)
          try {
            const resultado = await carregarRef.current()
            setData(resultado)
            tentativasRef.current = 0
            return resultado
          } catch (erro2) {
            setError(mensagemErro(erro2))
            return null
          }
        }
      }
      return null
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void recarregar()
  }, [recarregar, ...dependencias])

  return { data, setData, loading, error, recarregar }
}