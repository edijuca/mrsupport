import { cva, type VariantProps } from 'class-variance-authority'
import type { HTMLAttributes } from 'react'
import { rotulo } from '@/lib/format'
import { cn } from '@/lib/utils'

export const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors',
  {
    variants: {
      variant: {
        default: 'border-transparent bg-primary/10 text-primary',
        secondary: 'border-transparent bg-secondary text-secondary-foreground',
        destructive: 'border-transparent bg-destructive/10 text-destructive',
        outline: 'text-foreground',
        success: 'border-transparent bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
        warning: 'border-transparent bg-amber-500/10 text-amber-600 dark:text-amber-400',
        info: 'border-transparent bg-sky-500/10 text-sky-600 dark:text-sky-400',
      },
    },
    defaultVariants: { variant: 'default' },
  },
)

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />
}

function variantDeStatus(status: string): NonNullable<BadgeProps['variant']> {
  switch (status) {
    case 'online':
    case 'resolvido':
    case 'ativo':
    case 'Running':
    case 'OK':
      return 'success'
    case 'atencao':
    case 'em_analise':
    case 'warning':
    case 'error':
      return 'warning'
    case 'critico':
    case 'critical':
    case 'destructive':
      return 'destructive'
    case 'info':
    case 'aberto':
      return 'info'
    case 'offline':
    case 'ignorado':
    case 'inativo':
    case 'Stopped':
      return 'secondary'
    default:
      return 'outline'
  }
}

export interface StatusBadgeProps extends Omit<BadgeProps, 'variant'> {
  status: string | null | undefined
}

export function StatusBadge({ status, children, className, ...props }: StatusBadgeProps) {
  const valor = status ?? ''
  return (
    <Badge variant={variantDeStatus(valor)} className={className} {...props}>
      {children ?? rotulo(valor)}
    </Badge>
  )
}
