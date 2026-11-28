// The issues of Kirke Weekly live in the R2 bucket, not in this repository. The Worker serves the
// list at /weekly/index.json (newest first) and each issue at /weekly/{n}; Kirke's desk writes both
// when the owner publishes an issue, so a new issue needs no change to the site.
import { useEffect, useState } from 'react';

export interface Issue {
  number: number;
  title: string; // as printed on the issue
  dek: string;
  window_start: string; // the week it covers, YYYY-MM-DD
  window_end: string;
  published_at: string;
  url: string;
  pdf_url: string | null;
}

export type Issues = { state: 'loading' } | { state: 'ready'; issues: Issue[] } | { state: 'failed' };

// The newest issue, whichever it is: the Worker redirects to it. Also the link the pre-rendered home
// page carries until the list has come.
export const LATEST_HREF = '/weekly/latest';

let pending: Promise<Issue[]> | undefined;

// The list, fetched once per page view and shared by every component that shows it.
function loadIssues(): Promise<Issue[]> {
  pending ??= fetch('/weekly/index.json', { headers: { accept: 'application/json' } })
    .then((answer) => {
      if (!answer.ok) throw new Error(`HTTP ${answer.status}`);
      return answer.json() as Promise<{ issues?: Issue[] }>;
    })
    .then((data) => (Array.isArray(data.issues) ? data.issues : []))
    .catch((error: unknown) => {
      pending = undefined; // the next page that asks tries again
      throw error;
    });
  return pending;
}

export function useIssues(): Issues {
  const [issues, setIssues] = useState<Issues>({ state: 'loading' });
  useEffect(() => {
    let shown = true;
    loadIssues().then(
      (list) => shown && setIssues({ state: 'ready', issues: list }),
      () => shown && setIssues({ state: 'failed' }),
    );
    return () => {
      shown = false;
    };
  }, []);
  return issues;
}

export const issueHref = (issue: Issue): string => `/weekly/${issue.number}`;
export const pdfHref = (issue: Issue): string | null => (issue.pdf_url ? `/weekly/${issue.number}/report.pdf` : null);

// The week an issue covers ('8–14 November 2026'); the Worker uses the same function.
export { weekOf } from './week';
