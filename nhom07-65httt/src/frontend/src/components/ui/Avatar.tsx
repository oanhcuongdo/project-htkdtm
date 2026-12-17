'use client'

import { useState } from 'react'
import { cn } from '../../utils/cn'

interface AvatarProps {
  src?: string
  alt?: string
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
  fallback?: string
  status?: 'online' | 'offline' | 'busy' | null
  className?: string
}

const sizes = {
  xs: 'h-6 w-6 text-[10px]',
  sm: 'h-8 w-8 text-xs',
  md: 'h-10 w-10 text-sm',
  lg: 'h-12 w-12 text-base',
  xl: 'h-16 w-16 text-xl'
}

const statusColors = {
  online: 'bg-success',
  offline: 'bg-muted-foreground',
  busy: 'bg-destructive'
}

export function Avatar({ src, alt, size = 'md', fallback = '?', status = null, className = '' }: AvatarProps) {
  const normalizedSrc = src?.trim() || null
  const [failedSrc, setFailedSrc] = useState<string | null>(null)
  const imageSrc = normalizedSrc && normalizedSrc !== failedSrc ? normalizedSrc : null
  const baseClasses = cn(
    'relative inline-flex items-center justify-center rounded-full overflow-visible font-semibold text-primary-foreground bg-gradient-to-br from-primary to-accent shrink-0',
    sizes[size],
    className
  )

  return (
    <span className={baseClasses}>
      <span className="select-none">{fallback}</span>
      {imageSrc ? (
        <img
          src={imageSrc}
          alt={alt ?? ''}
          className="absolute inset-0 h-full w-full rounded-full object-cover"
          onError={() => setFailedSrc(imageSrc)}
        />
      ) : null}
      {status && (
        <span
          className={cn(
            'absolute bottom-0 right-0 z-10 h-2.5 w-2.5 rounded-full border-2 border-surface-elevated shadow-sm',
            statusColors[status]
          )}
        />
      )}
    </span>
  )
}
