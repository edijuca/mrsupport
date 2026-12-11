import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface EmptyStateProps {
  titulo?: string
  descricao?: string
  icone?: ReactNode
  acao?: ReactNode
  className?: string
}

export function EmptyState({ titulo = 'Nenhum registro encontrado.', descricao, icone, acao, className }: EmptyStateProps) {
  return (
    <div className={cn('flex flex-col items-center justify-center gap-3 px-4 py-8 text-center', className)}>
      {icone ? <div className="text-muted-foreground">{icone}</div> : null}
      <div className="space-y-1">
        <p className="font-medium">{titulo}</p>
        {descricao ? <p className="mx-auto max-w-md text-sm text-muted-foreground">{descricao}</p> : null}
      </div>
      {acao}
    </div>
  )
}
