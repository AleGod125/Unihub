import { localeTag } from '../../core/i18n/i18n';

/** "Lun" / "Mon" for an ISO weekday (1 = Monday), in the language in use. */
export function weekdayShort(weekday: number): string {
  const monday = new Date(2024, 0, 1 + ((weekday - 1) % 7));
  const text = new Intl.DateTimeFormat(localeTag(), { weekday: 'short' }).format(monday).replace('.', '');
  return text.charAt(0).toUpperCase() + text.slice(1);
}
