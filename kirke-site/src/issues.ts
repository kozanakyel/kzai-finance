// The issues of Kirke Weekly, newest first. Each one is a real file, public/weekly/{n}.html,
// served at /weekly/{n}. The home page links to the first entry; /weekly lists them all.
export interface Issue {
  n: number;
  href: string;
  dates: string;
  title: string; // as printed on the issue
}

export const ISSUES: Issue[] = [
  {
    n: 1,
    href: '/weekly/1',
    dates: '8–14 November 2026',
    title: 'Stop-loss orders did the selling',
  },
];

export const LATEST = ISSUES[0];
