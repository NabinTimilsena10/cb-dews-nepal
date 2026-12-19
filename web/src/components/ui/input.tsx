/* Form controls in the shadcn/ui style: Input, Textarea, Select and Field (label + hint + error). */
import type * as React from 'react'

import { cn } from '@/lib/utils'

const control =
  'w-full rounded-md border border-border bg-card px-3 py-2 text-base text-foreground shadow-xs placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:bg-muted aria-invalid:border-destructive aria-invalid:ring-1 aria-invalid:ring-destructive'

function Input({ className, ...props }: React.ComponentProps<'input'>) {
  return <input className={cn(control, 'h-11', className)} {...props} />
}

function Textarea({ className, ...props }: React.ComponentProps<'textarea'>) {
  return <textarea className={cn(control, 'min-h-24', className)} {...props} />
}

function Select({ className, ...props }: React.ComponentProps<'select'>) {
  return <select className={cn(control, 'h-11 pr-8', className)} {...props} />
}

/**
 * A label above a control, with an optional hint and error message. The control must have
 * id={id}; aria-describedby links the hint and error to it for screen readers.
 */
function Field({
  id,
  label,
  hint,
  error,
  className,
  children,
}: {
  id: string
  label: React.ReactNode
  hint?: React.ReactNode
  error?: string
  className?: string
  children: React.ReactNode
}) {
  return (
    <div className={cn('flex flex-col gap-1.5', className)}>
      <label htmlFor={id} className="font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
      {children}
      {error && (
        <p id={`${id}-error`} className="text-sm font-semibold text-destructive">
          {error}
        </p>
      )}
    </div>
  )
}

/** aria props for a control inside <Field>. */
// eslint-disable-next-line react-refresh/only-export-components -- tiny helper used with Field
export function describedBy(id: string, hint: boolean, error?: string) {
  const ids = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ')
  return { 'aria-describedby': ids || undefined, 'aria-invalid': error ? true : undefined }
}

export { Field, Input, Select, Textarea }
