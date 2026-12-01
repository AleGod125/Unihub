import { ChangeDetectionStrategy, Component, computed, input, linkedSignal } from '@angular/core';
import { localeTag } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatMonthYear, localIsoDate } from '../../format/format';

export interface DueItem {
  date: string;
  label: string;
}

interface Cell {
  iso: string;
  day: number;
  inMonth: boolean;
}

/** A read-only month calendar marking which days have something due. */
@Component({
  selector: 'app-due-calendar',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './due-calendar.html',
  styleUrl: './due-calendar.scss',
})
export class DueCalendar {
  readonly items = input<DueItem[]>([]);
  /** Already-translated text; the default is the localized "nothing due" line. */
  readonly emptyText = input<string | null>(null);

  // 2026-01-05 is a Monday.
  protected readonly dayLabels = computed(() => {
    const f = new Intl.DateTimeFormat(localeTag(), { weekday: 'short' });
    return Array.from({ length: 7 }, (_, i) => {
      const text = f.format(new Date(2026, 0, 5 + i));
      return text.charAt(0).toUpperCase() + text.slice(1);
    });
  });
  protected readonly today = localIsoDate();
  // Opens on the month of the next due item, so a calendar full of November never shows an empty October.
  private readonly cursor = linkedSignal(() => {
    const upcoming = this.items().map((i) => i.date.slice(0, 10)).filter((d) => d >= this.today).sort()[0];
    return startOfMonth(upcoming ? new Date(`${upcoming}T12:00:00`) : new Date());
  });

  protected readonly monthLabel = computed(() => formatMonthYear(this.cursor()));

  private readonly byDate = computed(() => {
    const map = new Map<string, string[]>();
    for (const item of this.items()) {
      const iso = item.date.slice(0, 10);
      const list = map.get(iso);
      if (list) list.push(item.label);
      else map.set(iso, [item.label]);
    }
    return map;
  });

  protected readonly weeks = computed(() => {
    const cursor = this.cursor();
    const year = cursor.getFullYear();
    const month = cursor.getMonth();
    const firstWeekday = (new Date(year, month, 1).getDay() + 6) % 7; // Monday = 0
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    const cells: Cell[] = [];
    for (let day = 1 - firstWeekday; cells.length < firstWeekday; day++) {
      cells.push(toCell(new Date(year, month, day), false));
    }
    for (let day = 1; day <= daysInMonth; day++) {
      cells.push(toCell(new Date(year, month, day), true));
    }
    for (let day = 1; cells.length % 7 !== 0; day++) {
      cells.push(toCell(new Date(year, month + 1, day), false));
    }

    const weeks: Cell[][] = [];
    for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7));
    return weeks;
  });

  protected labelsFor(iso: string): string[] {
    return this.byDate().get(iso) ?? [];
  }

  protected prevMonth(): void {
    this.cursor.update((c) => new Date(c.getFullYear(), c.getMonth() - 1, 1));
  }

  protected nextMonth(): void {
    this.cursor.update((c) => new Date(c.getFullYear(), c.getMonth() + 1, 1));
  }
}

function startOfMonth(date: Date): Date {
  return new Date(date.getFullYear(), date.getMonth(), 1);
}

function toCell(date: Date, inMonth: boolean): Cell {
  return { iso: localIsoDate(date), day: date.getDate(), inMonth };
}
