import { useEffect, useState } from 'react';
import { copy as t } from './copy';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { HomeBand } from './components/HomeBand';
import { Coins } from './components/Coins';
import { LatestIssue } from './components/LatestIssue';
import { HowItWorks } from './components/HowItWorks';
import { DoesAndNot } from './components/DoesAndNot';
import { Footer } from './components/Footer';
import { Weekly } from './components/Weekly';
import { HowKirkeWorks } from './components/HowKirkeWorks';
import { Unsubscribe } from './components/Unsubscribe';

// Four pages share this app: the home page, the list of weekly issues, how Kirke works and the page
// behind the "stop these mails" link. The issues themselves are pages in the R2 bucket, served by the Worker.
export type Page = 'home' | 'weekly' | 'how' | 'unsubscribe';

function currentPage(): Page {
  const path = window.location.pathname.replace(/\/+$/, '');
  if (path === '/weekly') return 'weekly';
  if (path === '/how-it-works') return 'how';
  if (path === '/unsubscribe') return 'unsubscribe';
  return 'home';
}

const TITLES: Record<Page, string> = {
  home: t.docTitle,
  weekly: `Kirke · ${t.indexTitle}`,
  how: `Kirke · ${t.navHowPage}`,
  unsubscribe: `Kirke · ${t.stopTitle}`,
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
          <HomeBand t={t} />
          <LatestIssue t={t} />
          <HowItWorks t={t} />
          <Coins t={t} />
          <DoesAndNot t={t} />
        </main>
      )}
      {page === 'weekly' && <Weekly t={t} />}
      {page === 'how' && <HowKirkeWorks t={t} />}
      {page === 'unsubscribe' && <Unsubscribe t={t} />}
      <Footer t={t} />
    </div>
  );
}
