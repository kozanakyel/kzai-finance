// The 38 simulated people as colours: the row of dots under the price line
// and the dots orbiting the BTC medallion share this one list.
const group = (count: number, color: string): string[] => Array<string>(count).fill(color);

export const TONES: string[] = [
  ...group(11, '#f2e9d8'),
  ...group(7, '#f6d9a4'),
  ...group(9, '#e8a93b'),
  ...group(3, '#17120e'),
  ...group(5, '#fbe9dc'),
  ...group(3, '#23465a'),
];
