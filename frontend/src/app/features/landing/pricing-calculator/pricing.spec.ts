import { clampStudents, estimateCost, formatCop, formatCount } from './pricing';

describe('UniHub Standard pricing', () => {
  it('matches the reference example for 5.000 students', () => {
    expect(estimateCost(5000)).toEqual({
      monthly: 25_000_000,
      semester: 150_000_000,
      annual: 300_000_000,
    });
  });

  it('charges nothing for zero students', () => {
    expect(estimateCost(0)).toEqual({ monthly: 0, semester: 0, annual: 0 });
  });

  it('keeps the student count a whole, bounded number', () => {
    expect(clampStudents(-20)).toBe(0);
    expect(clampStudents(1234.9)).toBe(1234);
    expect(clampStudents(Number.NaN)).toBe(0);
    expect(clampStudents(10_000_000)).toBe(500_000);
  });

  it('formats Colombian pesos with dot grouping', () => {
    expect(formatCop(150_000_000)).toBe('$150.000.000');
    expect(formatCount(5000)).toBe('5.000');
  });
});
