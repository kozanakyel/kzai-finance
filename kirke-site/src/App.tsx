import { useEffect, useState } from 'react';
import { copy, type Lang } from './copy';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { Coins } from './components/Coins';
import { LatestIssue } from './components/LatestIssue';
import { HowItWorks } from './components/HowItWorks';
import { DoesAndNot } from './components/DoesAndNot';
import { Footer } from './components/Footer';
import { Weekly } from './components/Weekly';
import { Unsubscribe } from './components/Unsubscribe';

const STORAGE_KEY = 'kirke.lang';

const isLang = (value: unknown): value is Lang => value === 'en' || value === 'tr';

// ?lang=tr|en wins, then the saved toggle, then the browser language.
function initialLang(): Lang {
  const fromUrl = new URLSearchParams(window.location.search).get('lang');
  if (isLang(fromUrl)) return fromUrl;
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (isLang(saved)) return saved;
  } catch {
    // storage is blocked: fall through to the browser language
  }
  return (navigator.language || '').toLowerCase().startsWith('tr') ? 'tr' : 'en';
}

// Three pages share this app: the home page, the list of weekly issues and the page behind the
// "stop these mails" link. The issues themselves are static files (public/haftalik/).
type Page = 'home' | 'weekly' | 'unsubscribe';

function currentPage(): Page {
  const path = window.location.pathname.replace(/\/+$/, '');
  if (path === '/haftalik') return 'weekly';
  if (path === '/unsubscribe') return 'unsubscribe';
  return 'home';
}

export function App() {
  const [lang, setLang] = useState<Lang>(initialLang);
  const [page] = useState<Page>(currentPage);
  const t = copy[lang];
  const title = page === 'weekly' ? `Kirke · ${t.indexTitle}` : page === 'unsubscribe' ? `Kirke · ${t.stopTitle}` : t.docTitle;

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = title;
  }, [lang, title]);

  const chooseLang = (next: Lang) => {
    setLang(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // storage is blocked: the choice lasts for this visit only
    }
    // Drop ?lang so a reload follows the toggle, not the old link.
    const url = new URL(window.location.href);
    if (url.searchParams.has('lang')) {
      url.searchParams.delete('lang');
      window.history.replaceState(null, '', url);
    }
  };

  return (
    <div className="k-page">
      <Header t={t} lang={lang} onLang={chooseLang} home={page === 'home'} />
      {page === 'home' && (
        <main>
          <Hero t={t} lang={lang} />
          <LatestIssue t={t} lang={lang} />
          <HowItWorks t={t} />
          <Coins t={t} />
          <DoesAndNot t={t} />
        </main>
      )}
      {page === 'weekly' && <Weekly t={t} lang={lang} />}
      {page === 'unsubscribe' && <Unsubscribe t={t} />}
      <Footer t={t} />
    </div>
  );
}
