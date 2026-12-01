import { formatInt } from '../../../shared/format/format';

/**
 * UniHub Standard pricing. One plan, charged to the institution by student
 * count. $30.000 COP per student per semester is the current reference price.
 */
export const PRICE_PER_STUDENT_SEMESTER = 30_000;
export const MONTHS_PER_SEMESTER = 6;
export const SEMESTERS_PER_YEAR = 2;
export const MAX_STUDENTS = 500_000;

export interface CostEstimate {
  monthly: number;
  semester: number;
  annual: number;
}

export function estimateCost(students: number): CostEstimate {
  const count = clampStudents(students);
  const semester = PRICE_PER_STUDENT_SEMESTER * count;
  return {
    monthly: semester / MONTHS_PER_SEMESTER,
    semester,
    annual: semester * SEMESTERS_PER_YEAR,
  };
}

export function clampStudents(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.min(MAX_STUDENTS, Math.max(0, Math.floor(value)));
}

/** "5.000" (es) or "5,000" (en). */
export function formatCount(value: number): string {
  return formatInt(Math.round(value));
}

/** "$150.000.000" (the currency code is set beside it). */
export function formatCop(value: number): string {
  return `$${formatCount(value)}`;
}
