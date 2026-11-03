import type { ReactNode } from 'react'
import { motion, useReducedMotion } from 'motion/react'

/**
 * The site's only entrance animation: fade + 20px rise, once, on scroll.
 * The prerendered HTML carries the hidden starting state, so the element
 * is the same on the server and the client either way; reduced motion only
 * makes the entrance instant. index.html shows it all when scripts are off.
 */
export function Reveal({
  children,
  delay = 0,
  className = '',
  as = 'div',
}: {
  children: ReactNode
  delay?: number
  className?: string
  /** `li` when it is the item of a list, so the list keeps only items. */
  as?: 'div' | 'li'
}) {
  const reduced = useReducedMotion()
  const Tag = as === 'li' ? motion.li : motion.div

  return (
    <Tag
      data-reveal=""
      className={className}
      initial={{ opacity: 0, y: 20 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: '-80px' }}
      transition={reduced ? { duration: 0 } : { duration: 0.5, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </Tag>
  )
}
