import { Moon, Sun } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useTheme } from './theme-provider'

export function ThemeToggle() {
  const { tema, alternar } = useTheme()
  const escuro = tema === 'dark'

  return (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      onClick={alternar}
      aria-label={escuro ? 'Ativar tema claro' : 'Ativar tema escuro'}
      title="Alternar tema"
    >
      {escuro ? <Sun /> : <Moon />}
    </Button>
  )
}
