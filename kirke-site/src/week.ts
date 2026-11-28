// The week an issue covers, shared by the app and the Worker (which writes it into the home page
// and the issue pages before the browser runs any script). No imports: the Worker bundles this file.

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];

// '8–14 November 2026', '29 November – 5 December 2026', '28 December 2026 – 3 January 2027'.
export function weekOf(issue: { window_start: string; window_end: string }): string {
  const [y1, m1, d1] = issue.window_start.split('-').map(Number);
  const [y2, m2, d2] = issue.window_end.split('-').map(Number);
  if (y1 !== y2) return `${d1} ${MONTHS[m1 - 1]} ${y1} – ${d2} ${MONTHS[m2 - 1]} ${y2}`;
  if (m1 !== m2) return `${d1} ${MONTHS[m1 - 1]} – ${d2} ${MONTHS[m2 - 1]} ${y2}`;
  return d1 === d2 ? `${d2} ${MONTHS[m2 - 1]} ${y2}` : `${d1}–${d2} ${MONTHS[m2 - 1]} ${y2}`;
}
