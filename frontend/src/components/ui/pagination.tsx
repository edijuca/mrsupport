import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from './button'

export interface PaginationProps {
  pagina: number
  paginas: number
  total?: number
  porPagina?: number
  aoMudar: (pagina: number) => void
}

export function Pagination({ pagina, paginas, total, porPagina, aoMudar }: PaginationProps) {
  const ultimaPagina = Math.max(1, paginas || 1)
  const atual = Math.min(Math.max(1, pagina || 1), ultimaPagina)

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/60 px-3 py-3 text-sm text-muted-foreground">
      <span>
        Página {atual} de {ultimaPagina}
        {total !== undefined ? ` · ${total} registro${total === 1 ? '' : 's'}` : ''}
        {porPagina !== undefined ? ` · ${porPagina} por página` : ''}
      </span>
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-label="Página anterior"
          disabled={atual <= 1}
          onClick={() => aoMudar(atual - 1)}
        >
          <ChevronLeft />
          Anterior
        </Button>
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-label="Próxima página"
          disabled={atual >= ultimaPagina}
          onClick={() => aoMudar(atual + 1)}
        >
          Próxima
          <ChevronRight />
        </Button>
      </div>
    </div>
  )
}
