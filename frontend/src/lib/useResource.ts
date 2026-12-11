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
  carregarRef.current = carregar

  const recarregar = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const resultado = await carregarRef.current()
      setData(resultado)
      return resultado
    } catch (erro) {
      setError(mensagemErro(erro))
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
