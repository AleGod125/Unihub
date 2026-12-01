import { appLang, localeTag, translate } from '../../core/i18n/i18n';

/**
 * Number and date formatting in the chosen language (es-CO: dot thousands, comma decimals; en-US the reverse).
 * Every function reads the language signal, so a template that calls it re-renders when the language changes.
 */

const numberFormats = new Map<string, Intl.NumberFormat>();
const dateFormats = new Map<string, Intl.DateTimeFormat>();

function numberFormat(options: Intl.NumberFormatOptions): Intl.NumberFormat {
  const key = `${localeTag()}|${JSON.stringify(options)}`;
  let format = numberFormats.get(key);
  if (!format) numberFormats.set(key, (format = new Intl.NumberFormat(localeTag(), options)));
  return format;
}

function dateFormat(options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const key = `${localeTag()}|${JSON.stringify(options)}`;
  let format = dateFormats.get(key);
  if (!format) dateFormats.set(key, (format = new Intl.DateTimeFormat(localeTag(), options)));
  return format;
}

const integer = { format: (v: number) => numberFormat({ maximumFractionDigits: 0 }).format(v) };
const oneDecimal = { format: (v: number) => numberFormat({ minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(v) };
const twoDecimals = { format: (v: number) => numberFormat({ minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v) };

export const DASH = '—';

export function formatInt(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : integer.format(value);
}

export function formatGrade(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : twoDecimals.format(value);
}

export function formatPct(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : `${oneDecimal.format(value)}${appLang() === 'en' ? '%' : ' %'}`;
}

/** $3.489.450.000 */
export function formatCop(value: number | null | undefined): string {
  return value === null || value === undefined ? DASH : `$${integer.format(value)}`;
}

/** $3.489 M (millions), for headline figures. */
export function formatCopMillions(value: number | null | undefined): string {
  if (value === null || value === undefined) return DASH;
  return `$${integer.format(Math.round(value / 1_000_000))} M`;
}

export function formatSigned(value: number, formatter: (n: number) => string): string {
  if (value === 0) return formatter(0);
  return `${value > 0 ? '+' : '−'}${formatter(Math.abs(value))}`;
}

const dayMonth = { format: (d: Date) => dateFormat({ day: 'numeric', month: 'short' }).format(d) };
const dayMonthTime = { format: (d: Date) => dateFormat({ day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).format(d) };
const weekdayDay = { format: (d: Date) => dateFormat({ weekday: 'long', day: 'numeric', month: 'long' }).format(d) };
const monthYear = { format: (d: Date) => dateFormat({ month: 'long', year: 'numeric' }).format(d) };
const timeOnly = { format: (d: Date) => dateFormat({ hour: '2-digit', minute: '2-digit', hour12: false }).format(d) };

/** "14 oct." — dates without a time are read as local calendar days. */
export function formatDate(value: string | null | undefined): string {
  if (!value) return DASH;
  return dayMonth.format(value.length === 10 ? new Date(`${value}T12:00:00`) : new Date(value));
}

/** "14 oct., 15:30" */
export function formatDateTime(value: string | null | undefined): string {
  return value ? dayMonthTime.format(new Date(value)) : DASH;
}

/** "Martes, 14 de octubre" (sentence case: only the first letter is capitalised). */
export function formatLongDay(value: string | null | undefined): string {
  if (!value) return DASH;
  const text = weekdayDay.format(value.length === 10 ? new Date(`${value}T12:00:00`) : new Date(value));
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** "Octubre 2026" (sentence case). */
export function formatMonthYear(date: Date): string {
  const text = monthYear.format(date);
  return text.charAt(0).toUpperCase() + text.slice(1);
}

/** Today (or a date) as AAAA-MM-DD in the viewer's own calendar, not UTC. */
export function localIsoDate(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function formatTime(value: string | null | undefined): string {
  return value ? timeOnly.format(new Date(value)) : DASH;
}

/** "Vence en 3 días", "Vence mañana", "Venció hace 2 días" for deadlines. */
export function formatDue(value: string | null | undefined): string {
  if (!value) return translate('fmt.noDue');
  const ms = new Date(value).getTime() - Date.now();
  const hours = Math.round(ms / 3_600_000);
  if (hours < 0) {
    const days = Math.max(1, Math.round(-hours / 24));
    return days === 1 ? translate('fmt.dueYesterday') : translate('fmt.dueAgo', { count: days });
  }
  if (hours < 24) return hours <= 1 ? translate('fmt.dueLessHour') : translate('fmt.dueHours', { count: hours });
  const days = Math.round(hours / 24);
  return days === 1 ? translate('fmt.dueTomorrow') : translate('fmt.dueDays', { count: days });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
