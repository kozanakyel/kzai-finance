import { useEffect, useState } from 'react';
import { copy, type Lang } from './copy';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { Coins } from './components/Coins';
import { SampleReport } from './components/SampleReport';
import { HowItWorks } from './components/HowItWorks';
import { DoesAndNot } from './components/DoesAndNot';
import { Footer } from './components/Footer';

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

export function App() {
  const [lang, setLang] = useState<Lang>(initialLang);
  const t = copy[lang];

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t.docTitle;
  }, [lang, t.docTitle]);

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
      <Header t={t} lang={lang} onLang={chooseLang} />
      <main>
        <Hero t={t} lang={lang} />
        <Coins t={t} />
        <SampleReport t={t} />
        <HowItWorks t={t} />
        <DoesAndNot t={t} />
      </main>
      <Footer t={t} />
    </div>
  );
}
