import { createContext, useContext, useState, type HTMLAttributes, type ReactNode } from 'react'
import { cn } from '@/lib/utils'

interface TabsContextValue {
  value: string
  setValue: (valor: string) => void
}

const TabsContext = createContext<TabsContextValue | null>(null)

function useTabs() {
  const contexto = useContext(TabsContext)
  if (!contexto) throw new Error('Tabs deve ser usado com TabsList e TabsContent.')
  return contexto
}

export interface TabsProps extends Omit<HTMLAttributes<HTMLDivElement>, 'onChange'> {
  value?: string
  defaultValue?: string
  onValueChange?: (valor: string) => void
  children: ReactNode
}

export function Tabs({ value, defaultValue = '', onValueChange, children, className, ...props }: TabsProps) {
  const [interno, setInterno] = useState(defaultValue)
  const atual = value ?? interno

  const setValue = (valor: string) => {
    if (value === undefined) setInterno(valor)
    onValueChange?.(valor)
  }

  return (
    <TabsContext.Provider value={{ value: atual, setValue }}>
      <div className={cn('space-y-4', className)} {...props}>{children}</div>
    </TabsContext.Provider>
  )
}

export function TabsList({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      role="tablist"
      className={cn('flex w-full flex-wrap gap-1 overflow-x-auto border-b border-border', className)}
      {...props}
    />
  )
}

export interface TabsTriggerProps extends HTMLAttributes<HTMLButtonElement> {
  value: string
}

export function TabsTrigger({ value, className, children, ...props }: TabsTriggerProps) {
  const { value: atual, setValue } = useTabs()
  const ativo = atual === value
  return (
    <button
      type="button"
      role="tab"
      aria-selected={ativo}
      data-state={ativo ? 'active' : 'inactive'}
      onClick={() => setValue(value)}
      className={cn(
        'whitespace-nowrap border-b-2 border-transparent px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
        ativo && 'border-primary text-foreground',
        className,
      )}
      {...props}
    >
      {children}
    </button>
  )
}

export interface TabsContentProps extends HTMLAttributes<HTMLDivElement> {
  value: string
}

export function TabsContent({ value, className, children, ...props }: TabsContentProps) {
  const { value: atual } = useTabs()
  if (atual !== value) return null
  return (
    <div role="tabpanel" className={cn('focus:outline-none', className)} {...props}>
      {children}
    </div>
  )
}
