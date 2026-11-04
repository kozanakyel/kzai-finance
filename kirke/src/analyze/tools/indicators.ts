const round = (value: number): number => Number(value.toFixed(4));

export function sma(values: number[], period: number): number | null {
  if (values.length < period) return null;
  const window = values.slice(-period);
  return round(window.reduce((sum, value) => sum + value, 0) / period);
}

export function ema(values: number[], period: number): number | null {
  if (values.length < period) return null;
  const k = 2 / (period + 1);
  let current = values.slice(0, period).reduce((sum, value) => sum + value, 0) / period;
  for (const value of values.slice(period)) current = value * k + current * (1 - k);
  return round(current);
}

// Wilder's RSI.
export function rsi(values: number[], period = 14): number | null {
  if (values.length <= period) return null;
  let gain = 0;
  let loss = 0;
  for (let i = 1; i <= period; i++) {
    const change = values[i]! - values[i - 1]!;
    if (change >= 0) gain += change;
    else loss -= change;
  }
  gain /= period;
  loss /= period;
  for (let i = period + 1; i < values.length; i++) {
    const change = values[i]! - values[i - 1]!;
    gain = (gain * (period - 1) + Math.max(change, 0)) / period;
    loss = (loss * (period - 1) + Math.max(-change, 0)) / period;
  }
  if (loss === 0) return gain === 0 ? 50 : 100;
  return round(100 - 100 / (1 + gain / loss));
}

export function percentChange(values: number[], periodsBack: number): number | null {
  const last = values.at(-1);
  const previous = values.at(-1 - periodsBack);
  if (last === undefined || previous === undefined || previous === 0) return null;
  return round(((last - previous) / previous) * 100);
}
