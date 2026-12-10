import type { ReactNode } from 'react'

/** 1184px of content inside 48px side padding on desktop (the canvas grid), 20px on a phone. */
export function Container({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  return (
    <div className={`mx-auto w-full max-w-[1280px] px-5 sm:px-8 lg:px-12 ${className}`}>
      {children}
    </div>
  )
}
