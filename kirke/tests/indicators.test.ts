import { describe, expect, it } from 'vitest';
import { ema, percentChange, rsi, sma } from '../src/analyze/tools/indicators';

describe('indicators', () => {
  it('sma averages the last values and needs enough data', () => {
    expect(sma([1, 2, 3, 4], 2)).toBe(3.5);
    expect(sma([1], 2)).toBeNull();
  });

  it('ema starts from the sma and follows new values', () => {
    expect(ema([2, 4, 6], 2)).toBe(5);
    expect(ema([1], 2)).toBeNull();
  });

  it('rsi handles one-way markets and matches a known value', () => {
    const rising = Array.from({ length: 20 }, (_, i) => i + 1);
    expect(rsi(rising)).toBe(100);
    expect(rsi(rising.toReversed())).toBe(0);
    expect(rsi(Array(20).fill(5))).toBe(50);
    expect(rsi([1, 2])).toBeNull();
    // Wilder's textbook example.
    const closes = [44.34, 44.09, 44.15, 43.61, 44.33, 44.83, 45.1, 45.42, 45.84, 46.08, 45.89, 46.03, 45.61, 46.28, 46.28];
    expect(rsi(closes)).toBeCloseTo(70.46, 0);
  });

  it('percentChange compares with an earlier value', () => {
    expect(percentChange([100, 110], 1)).toBe(10);
    expect(percentChange([100], 1)).toBeNull();
  });
});
