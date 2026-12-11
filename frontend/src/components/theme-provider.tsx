import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Tema = 'light' | 'dark'

interface ThemeContextValue {
  tema: Tema
  alternar: () => void
  definirTema: (tema: Tema) => void
}

const CHAVE_TEMA = 'mrsupport_theme'
const ThemeContext = createContext<ThemeContextValue | null>(null)

function temaInicial(): Tema {
  if (typeof window === 'undefined') return 'light'
  const salvo = window.localStorage.getItem(CHAVE_TEMA)
  if (salvo === 'light' || salvo === 'dark') return salvo
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [tema, setTema] = useState<Tema>(temaInicial)

  useEffect(() => {
    const raiz = document.documentElement
    raiz.classList.toggle('dark', tema === 'dark')
    raiz.style.colorScheme = tema
    window.localStorage.setItem(CHAVE_TEMA, tema)
  }, [tema])

  return (
    <ThemeContext.Provider
      value={{
        tema,
        alternar: () => setTema((atual) => (atual === 'dark' ? 'light' : 'dark')),
        definirTema: setTema,
      }}
    >
      {children}
    </ThemeContext.Provider>
  )
}

export function useTheme() {
  const contexto = useContext(ThemeContext)
  if (!contexto) throw new Error('useTheme deve ser usado dentro de ThemeProvider')
  return contexto
}
