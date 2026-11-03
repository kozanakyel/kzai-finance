import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { SITE } from '../data/site'

function setMeta(attr: 'name' | 'property', key: string, content: string) {
  let el = document.head.querySelector<HTMLMetaElement>(`meta[${attr}="${key}"]`)
  if (!el) {
    el = document.createElement('meta')
    el.setAttribute(attr, key)
    document.head.appendChild(el)
  }
  el.content = content
}

/**
 * Per-route title, description and canonical. `title` is the page's own
 * name; the home page passes null and gets the site title.
 */
export function usePageMeta(title: string | null, description: string = SITE.description) {
  const { pathname } = useLocation()
  useEffect(() => {
    const full = title ? `${title} · KZAI` : `KZAI · ${SITE.slogan.replace(/\.$/, '')}`
    document.title = full
    setMeta('name', 'description', description)
    setMeta('property', 'og:title', full)
    setMeta('property', 'og:description', description)
    setMeta('property', 'og:url', `${SITE.origin}${pathname}`)
    let link = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
    if (!link) {
      link = document.createElement('link')
      link.rel = 'canonical'
      document.head.appendChild(link)
    }
    link.href = `${SITE.origin}${pathname}`
  }, [title, description, pathname])
}
