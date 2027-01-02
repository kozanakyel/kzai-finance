import * as React from 'react'

export function Cover({date, href, story, children}: {date:string; href:string; story?: string | null; children?: React.ReactNode}) {
  const [failed, setFailed] = React.useState(false)
  const image = React.useRef<HTMLImageElement>(null)
  React.useEffect(() => {
    // A server-rendered image can fail before hydration attaches onError.
    if (image.current?.complete && !image.current.naturalWidth) setFailed(true)
  }, [])
  if (failed || date < '2026-12-28') return null
  return <div className={children ? 'paper-cover' : 'daily-art'}>
    {children}
    <a href={href}>
      <img ref={image} src={'/api/cover/engraving/'+date} width="1600" height="900"
        alt={story ? 'Illustration of the paper’s front-page story: '+story : 'Morning Paper cover for '+date} onError={() => setFailed(true)} />
      {story && <strong>From the paper: {story}</strong>}
      <span>Morning Paper ↗ <i>AI illustration</i></span>
    </a>
  </div>
}
