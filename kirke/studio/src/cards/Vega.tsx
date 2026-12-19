import { EvChip } from '../EvChip';
import { useEffect, useRef, useState } from 'react';
import type { HtmlCard, VegaCard } from '../types';

// Kirke's palette for every Vega-Lite chart: dark ground, bone ink, terracotta first.
const CONFIG = {
  background: 'transparent',
  font: 'Inter Variable, Inter, system-ui, sans-serif',
  view: { stroke: 'transparent' },
  axis: { domainColor: '#3a3631', gridColor: '#262626', tickColor: '#3a3631', labelColor: '#9b9488', titleColor: '#9b9488', labelFont: 'IBM Plex Mono', labelFontSize: 10 },
  legend: { labelColor: '#F2E9D8', titleColor: '#9b9488', labelFontSize: 11 },
  title: { color: '#F2E9D8' },
  range: { category: ['#E2623A', '#F2E9D8', '#7FB2CC', '#E8A93B', '#8fbf8a', '#c79bd6', '#9b9488', '#e06a5a'] },
  mark: { color: '#E2623A' },
  line: { strokeWidth: 1.6 },
};

/** True when the spec's data reached the view but every derived data set (after filters and transforms) is empty:
 *  the chart would show bare axes. A spec without transforms is judged by its source rows. */
function drewNothing(view: any): boolean {
  try {
    const names = Object.keys(view.getState({ data: () => true, signals: () => false, recurse: true }).data || {})
      .filter((n) => n !== 'root' && !n.startsWith('_') && !n.endsWith('_marks'));
    const rows = (n: string) => { try { return (view.data(n) as unknown[]).length; } catch { return null; } };
    const derived = names.filter((n) => !n.startsWith('source_')).map(rows).filter((n): n is number => n !== null);
    const sources = names.filter((n) => n.startsWith('source_')).map(rows).filter((n): n is number => n !== null);
    const judged = derived.length ? derived : sources;
    return judged.length > 0 && judged.every((n) => n === 0);
  } catch {
    return false;
  }
}

/** An interactive Vega-Lite chart. The library is loaded only when a card needs it. */
export function Vega({ card }: { card: VegaCard }) {
  const box = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let view: { finalize: () => void } | null = null;
    let gone = false;
    (async () => {
      try {
        const { default: embed } = await import('vega-embed');
        if (gone || !box.current) return;
        const spec = { ...card.spec, width: 'container', autosize: { type: 'fit', contains: 'padding' }, config: CONFIG } as any;
        const result = await embed(box.current, spec, { actions: { export: true, source: false, compiled: false, editor: false }, renderer: 'svg' });
        view = result;
        if (!gone && drewNothing(result.view)) setError('this chart has no rows to draw: a filter or transform dropped them all');
      } catch (e) {
        setError(String(e));
      }
    })();
    // A spec with width "container" re-measures on window resize only; the board also changes width when the divider
    // between chat and board moves, so pass that on.
    let last = 0;
    let timer: number | undefined;
    const ro = new ResizeObserver(([e]) => {
      const w = Math.round(e.contentRect.width);
      if (!last) { last = w; return; }
      if (w === last) return;
      last = w;
      clearTimeout(timer);
      timer = window.setTimeout(() => window.dispatchEvent(new Event('resize')), 60);
    });
    if (box.current) ro.observe(box.current);
    return () => { gone = true; ro.disconnect(); clearTimeout(timer); view?.finalize(); };
  }, [card.spec]);
  return (
    <figure className="vega">
      <figcaption>{card.title}</figcaption>
      {error ? <p className="dim mono">chart error: {error}</p> : <div ref={box} className="vega-box" />}
      <p>{card.reading} {card.sources.map((s) => (/^E\d+$/.test(s) ? <EvChip key={s} id={s} /> : <span key={s} className="chip ev">{s}</span>))}</p>
    </figure>
  );
}

// No network, no fonts or scripts from outside, no forms or popups: the page can only draw.
const CSP = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:";

// Libraries a page may ask for, inlined into the frame (it has no network). Loaded only when a page needs one.
const LIBS: Record<string, () => Promise<{ default: string }>> = {
  d3: () => import('../../node_modules/d3/dist/d3.min.js?raw'),
  chartjs: () => import('../../node_modules/chart.js/dist/chart.umd.min.js?raw'),
};

// The page's data arrives by postMessage after load (as in MCP Apps), kept apart from the page's code.
const BOOT = `<script>window.kirke={data:null,_f:[],onData:function(f){this._f.push(f);if(this.data!==null)f(this.data);}};`
  + `addEventListener('message',function(e){if(e.source!==parent||!e.data||e.data.type!=='kirke-data')return;`
  + `kirke.data=e.data.data;kirke._f.forEach(function(f){f(kirke.data);});});</script>`;

// The page fits its card: an SVG drawn at a fixed size gets a viewBox and scales down to the card's width, a page
// still wider than the card is zoomed out, and the frame grows to the page's height (it tells Studio by postMessage),
// so the card never shows a scrollbar of its own.
const FIT_STYLE = '<style>html{color-scheme:dark}html,body{overflow:hidden}svg,canvas,img,video{max-width:100%}svg{height:auto}</style>';
const FIT = `<script>(function(){var busy=false;function fit(){if(busy)return;busy=true;`
  + `document.querySelectorAll('svg').forEach(function(s){if(s.parentNode.closest&&s.parentNode.closest('svg'))return;if(s.getAttribute('viewBox')&&!s.dataset.kw)return;`
  + `var a=function(n,px){var v=s.getAttribute(n);return v&&/^[\\d.]+(px)?$/.test(v.trim())?parseFloat(v):px;};`
  + `var w=+s.dataset.kw||a('width',s.clientWidth),h=+s.dataset.kh||a('height',s.clientHeight),bb=null;try{bb=s.getBBox();}catch(e){}`
  + `if(bb&&bb.width>0){w=Math.max(w,bb.x+bb.width+2);h=Math.max(h,bb.y+bb.height+2);}if(!(w>0&&h>0))return;`
  + `if(!s.dataset.kw){s.dataset.kw=w;s.dataset.kh=h;}s.setAttribute('viewBox','0 0 '+w+' '+h);s.setAttribute('preserveAspectRatio','xMidYMid meet');});`
  + `var b=document.body;b.style.zoom='';var W=document.documentElement.clientWidth,S=document.documentElement.scrollWidth;if(S>W+1)b.style.zoom=String(W/S);`
  + `var z=parseFloat(b.style.zoom)||1;parent.postMessage({type:'kirke-height',h:Math.ceil(b.scrollHeight*z)},'*');busy=false;}`
  + `addEventListener('load',fit);new ResizeObserver(fit).observe(document.documentElement);`
  + `new MutationObserver(function(){setTimeout(fit,0);}).observe(document.documentElement,{childList:true,subtree:true});})();</script>`;

/** A page Kirke wrote, run in a sandboxed frame (scripts on, no same-origin: it cannot reach Studio or its cookies). */
export function Html({ card }: { card: HtmlCard }) {
  const frame = useRef<HTMLIFrameElement>(null);
  const [doc, setDoc] = useState<string | null>(null);
  useEffect(() => {
    let gone = false;
    (async () => {
      const libs = await Promise.all((card.libs || []).filter((l) => LIBS[l]).map((l) => LIBS[l]().then((m) => m.default)));
      if (gone) return;
      const scripts = libs.map((code) => `<script>${code.replace(/<\/script/gi, '<\\/script')}</script>`).join('');
      setDoc(`<!DOCTYPE html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${CSP}">`
        + `<style>html,body{margin:0;background:#151514;color:#F2E9D8;font:14px/1.45 system-ui,sans-serif}</style>${FIT_STYLE}${BOOT}${scripts}</head>`
        + `<body>${card.html}${FIT}</body></html>`);
    })();
    return () => { gone = true; };
  }, [card.html, card.libs]);
  const send = () => frame.current?.contentWindow?.postMessage({ type: 'kirke-data', data: card.data ?? null }, '*');
  const [height, setHeight] = useState<number>(card.height);
  useEffect(() => {
    const on = (e: MessageEvent) => {
      if (e.source !== frame.current?.contentWindow || e.data?.type !== 'kirke-height') return;
      const h = Number(e.data.h);
      if (Number.isFinite(h) && h > 0) setHeight(Math.max(160, Math.min(1200, Math.ceil(h))));
    };
    window.addEventListener('message', on);
    return () => window.removeEventListener('message', on);
  }, []);
  return (
    <figure className="html-card">
      <figcaption>{card.title}</figcaption>
      {doc && <iframe ref={frame} title={card.title} sandbox="allow-scripts" srcDoc={doc} onLoad={send} scrolling="no" style={{ height }} referrerPolicy="no-referrer" />}
      {card.sources.length > 0 && <p>{card.sources.map((s) => (/^E\d+$/.test(s) ? <EvChip key={s} id={s} /> : <span key={s} className="chip ev">{s}</span>))}</p>}
    </figure>
  );
}
