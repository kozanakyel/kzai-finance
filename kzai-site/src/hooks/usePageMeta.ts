import { createContext, useContext, useEffect } from 'react'
import { useLocation } from 'react-router-dom'
import { SITE } from '../data/site'
import { citationTags, publications } from '../data/publications'
import { ogImagePath } from '../routes'

/** What the prerender step writes into a page's <head>; `name` (null on
 *  the home page) also titles the page's share card. */
export type Head = { name: string | null; title: string; description: string; url: string; image: string }

/**
 * Set only by the build's server render (src/entry-server.tsx): the page
 * reports its head here during render, since effects never run there.
 */
export const HeadContext = createContext<{ head?: Head } | null>(null)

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
 * Per-route title, description, canonical and share card. `title` is the
 * page's own name; the home page passes null and gets the site title.
 */
export function usePageMeta(title: string | null, description: string = SITE.description) {
  const { pathname } = useLocation()
  const full = title ? `${title} · KZAI` : `KZAI · ${SITE.slogan.replace(/\.$/, '')}`
  const url = `${SITE.origin}${pathname}`
  const image = `${SITE.origin}${ogImagePath(pathname)}`

  const server = useContext(HeadContext)
  if (server) server.head = { name: title, title: full, description, url, image }

  useEffect(() => {
    // Keep citation tools in sync on client navigation as well as direct visits.
    document.head.querySelectorAll('meta[name^="citation_"]').forEach(tag => tag.remove())
    const paper = publications.find(p => p.path === pathname)
    if (paper) {
      for (const [key, value] of Object.entries(citationTags(paper, url))) setMeta('name', key, value)
    }
    document.title = full
    setMeta('name', 'description', description)
    setMeta('property', 'og:title', full)
    setMeta('property', 'og:description', description)
    setMeta('property', 'og:url', url)
    setMeta('property', 'og:image', image)
    let link = document.head.querySelector<HTMLLinkElement>('link[rel="canonical"]')
    if (!link) {
      link = document.createElement('link')
      link.rel = 'canonical'
      document.head.appendChild(link)
    }
    link.href = url
  }, [full, description, url, image, pathname])
}
