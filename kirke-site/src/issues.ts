import type { Lang } from './copy';

// The issues of Kirke Haftalık, newest first. Each one is a real file, public/haftalik/{n}.html,
// served at /haftalik/{n}. The home page links to the first entry; /haftalik lists them all.
export interface Issue {
  n: number;
  href: string;
  dates: Record<Lang, string>;
  title: string; // as printed on the issue, in Turkish
  titleEn: string; // a plain translation, shown beside the title on the English page
}

export const ISSUES: Issue[] = [
  {
    n: 1,
    href: '/haftalik/1',
    dates: { tr: '8–14 Kasım 2026', en: '8–14 November 2026' },
    title: 'Satışı zarar-kes emirleri yaptı',
    titleEn: 'Stop-loss orders did the selling',
  },
];

export const LATEST = ISSUES[0];
