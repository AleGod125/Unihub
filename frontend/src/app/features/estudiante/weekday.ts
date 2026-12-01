import { localeTag } from '../../core/i18n/i18n';

/** ISO weekday (1 = Monday … 7 = Sunday) in the chosen language; 2024-01-01 was a Monday. */
export function dayName(weekday: number): string {
  return new Intl.DateTimeFormat(localeTag(), { weekday: 'long' }).format(new Date(2024, 0, weekday));
}

/** "Lun" / "Mon": the first three letters, capitalised. */
export function dayShort(weekday: number): string {
  const text = dayName(weekday).slice(0, 3);
  return text.charAt(0).toUpperCase() + text.slice(1);
}
