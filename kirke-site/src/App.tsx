import { useEffect, useState } from 'react';
import { copy as t } from './copy';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { Coins } from './components/Coins';
import { PriceLine } from './components/PriceLine';
import { LatestIssue } from './components/LatestIssue';
import { AskSection } from './components/AskSection';
import { HowKirkeSteps } from './components/HowKirkeSteps';
import { DoesAndNot } from './components/DoesAndNot';
import { Footer } from './components/Footer';
import { Weekly } from './components/Weekly';
import { HowKirkeWorks } from './components/HowKirkeWorks';
import { Unsubscribe } from './components/Unsubscribe';
import { Privacy } from './components/Privacy';
import { Studio } from './components/Studio';

// Six pages share this app: the home page, the list of weekly issues, how Kirke works, Kirke Studio, the
// privacy page and the page behind the "stop these mails" link. The issues themselves are pages in the R2
// bucket, served by the Worker.
export type Page = 'home' | 'weekly' | 'how' | 'privacy' | 'unsubscribe' | 'studio';

function currentPage(): Page {
  const path = window.location.pathname.replace(/\/+$/, '');
  if (path === '/weekly') return 'weekly';
  if (path === '/how-it-works') return 'how';
  if (path === '/privacy') return 'privacy';
  if (path === '/unsubscribe') return 'unsubscribe';
  if (path === '/studio') return 'studio';
  return 'home';
}

const TITLES: Record<Page, string> = {
  home: t.docTitle,
  weekly: `Kirke · ${t.indexTitle}`,
  how: `Kirke · ${t.navHowPage}`,
  privacy: `Kirke · ${t.privacyLink}`,
  unsubscribe: `Kirke · ${t.stopTitle}`,
  studio: `Kirke · ${t.studioTitle}`,
};

// `page` is given only when the page is pre-rendered at build time (src/entry-server.tsx).
export function App({ page: given }: { page?: Page }) {
  const [page] = useState<Page>(() => given ?? currentPage());
  const title = TITLES[page];

  useEffect(() => {
    document.title = title;
  }, [title]);

  // A link such as /#ask from another page arrives before the page is drawn: go to its target once it is.
  useEffect(() => {
    const id = window.location.hash.slice(1);
    if (id) document.getElementById(id)?.scrollIntoView();
  }, []);

  return (
    <div className="k-page">
      <Header t={t} home={page === 'home'} />
      {page === 'home' && (
        <main>
          <Hero t={t} />
          <LatestIssue t={t} />
          <AskSection t={t} />
          <PriceLine t={t} />
          <HowKirkeSteps t={t} />
          <Coins t={t} />
          <DoesAndNot t={t} />
        </main>
      )}
      {page === 'weekly' && <Weekly t={t} />}
      {page === 'how' && <HowKirkeWorks t={t} />}
      {page === 'privacy' && <Privacy t={t} />}
      {page === 'unsubscribe' && <Unsubscribe t={t} />}
      {page === 'studio' && <Studio t={t} />}
      <Footer t={t} />
    </div>
  );
}
