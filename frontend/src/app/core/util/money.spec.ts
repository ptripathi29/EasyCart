import { formatInr } from './money';

describe('formatInr', () => {
  it('prefixes a Decimal string with the rupee symbol', () => {
    expect(formatInr('499.00')).toBe('₹499.00');
  });
});
