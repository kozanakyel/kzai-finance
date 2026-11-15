import { useEffect, useState } from 'react';
import { copy as t } from './copy';
import { Header } from './components/Header';
import { Hero } from './components/Hero';
import { Coins } from './components/Coins';
import { LatestIssue } from './components/LatestIssue';
import { HowItWorks } from './components/HowItWorks';
import { DoesAndNot } from './components/DoesAndNot';
import { Footer } from './components/Footer';
import { Weekly } from './components/Weekly';
import { Unsubscribe } from './components/Unsubscribe';

// Three pages share this app: the home page, the list of weekly issues and the page behind the
// "stop these mails" link. The issues themselves are static files (public/weekly/).
type Page = 'home' | 'weekly' | 'unsubscribe';

function currentPage(): Page {
  const path = window.location.pathname.replace(/\/+$/, '');
  if (path === '/weekly') return 'weekly';
  if (path === '/unsubscribe') return 'unsubscribe';
  return 'home';
}

export function App() {
  const [page] = useState<Page>(currentPage);
  const title = page === 'weekly' ? `Kirke · ${t.indexTitle}` : page === 'unsubscribe' ? `Kirke · ${t.stopTitle}` : t.docTitle;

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
          <HowItWorks t={t} />
          <Coins t={t} />
          <DoesAndNot t={t} />
        </main>
      )}
      {page === 'weekly' && <Weekly t={t} />}
      {page === 'unsubscribe' && <Unsubscribe t={t} />}
      <Footer t={t} />
    </div>
  );
}
