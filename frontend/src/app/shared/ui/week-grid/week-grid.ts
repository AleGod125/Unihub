import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { localeTag } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

export interface WeekBlock {
  id: string;
  weekday: number;
  startsAt: string;
  endsAt: string;
  title: string;
  detail?: string | null;
  /** default: a confirmed class · preview: a group being considered · conflict: clashes with another block. */
  tone?: 'default' | 'preview' | 'conflict';
  link?: unknown[] | string | null;
}

/** Weekday (1 = Monday … 7 = Sunday) in the chosen language: "Lun" / "Mon" (short), "lunes" / "Monday" (long). 2026-01-05 is a Monday. */
export function weekdayName(weekday: number, style: 'short' | 'long'): string {
  const text = new Intl.DateTimeFormat(localeTag(), { weekday: style }).format(new Date(2026, 0, 4 + weekday));
  return style === 'short' ? text.charAt(0).toUpperCase() + text.slice(1) : text;
}
const HOUR_PX = 44;

function minutes(hhmm: string): number {
  const [h, m] = hhmm.split(':').map(Number);
  return h * 60 + (m || 0);
}

interface Placed extends WeekBlock {
  top: number;
  height: number;
  lane: number;
  lanes: number;
}

/**
 * The week as a timetable: Monday to Saturday (Sunday when used), one column
 * per day, blocks placed by time. Overlapping blocks sit side by side so a
 * clash is visible as a clash. Today's column carries a live "now" line.
 */
@Component({
  selector: 'app-week-grid',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './week-grid.html',
  styleUrl: './week-grid.scss',
})
export class WeekGrid {
  readonly blocks = input.required<WeekBlock[]>();
  /** Already-translated text; the defaults are the localized "weekly schedule" / "no classes" lines. */
  readonly label = input<string | null>(null);
  readonly emptyText = input<string | null>(null);

  private readonly now = signal(new Date());
  protected readonly hourPx = HOUR_PX;

  protected readonly days = computed(() => {
    const usesSunday = this.blocks().some((b) => b.weekday === 7);
    return (usesSunday ? [1, 2, 3, 4, 5, 6, 7] : [1, 2, 3, 4, 5, 6]).map((d) => ({ weekday: d, label: weekdayName(d, 'short'), name: weekdayName(d, 'long') }));
  });

  protected readonly range = computed(() => {
    const blocks = this.blocks();
    const start = Math.min(7 * 60, ...blocks.map((b) => minutes(b.startsAt)));
    const end = Math.max(18 * 60, ...blocks.map((b) => minutes(b.endsAt)));
    return { start: Math.floor(start / 60) * 60, end: Math.ceil(end / 60) * 60 };
  });

  protected readonly hours = computed(() => {
    const { start, end } = this.range();
    const rows: number[] = [];
    for (let m = start; m < end; m += 60) rows.push(m / 60);
    return rows;
  });

  protected readonly height = computed(() => ((this.range().end - this.range().start) / 60) * HOUR_PX);

  /** Blocks per day, with overlapping ones split into lanes. */
  protected readonly placed = computed(() => {
    const { start } = this.range();
    const byDay = new Map<number, Placed[]>();
    for (const day of this.days()) {
      const items = this.blocks()
        .filter((b) => b.weekday === day.weekday)
        .map((b) => ({ ...b, s: minutes(b.startsAt), e: minutes(b.endsAt) }))
        .sort((a, b) => a.s - b.s || a.e - b.e);
      const placed: Placed[] = [];
      let cluster: (typeof items)[number][] = [];
      let clusterEnd = -1;
      const flush = () => {
        const lanesEnd: number[] = [];
        const assigned = cluster.map((item) => {
          let lane = lanesEnd.findIndex((end) => end <= item.s);
          if (lane === -1) {
            lane = lanesEnd.length;
            lanesEnd.push(item.e);
          } else lanesEnd[lane] = item.e;
          return { item, lane };
        });
        for (const { item, lane } of assigned) {
          placed.push({
            ...item,
            top: ((item.s - start) / 60) * HOUR_PX,
            height: Math.max(22, ((item.e - item.s) / 60) * HOUR_PX - 3),
            lane,
            lanes: lanesEnd.length,
          });
        }
        cluster = [];
      };
      for (const item of items) {
        if (cluster.length && item.s >= clusterEnd) flush();
        cluster.push(item);
        clusterEnd = Math.max(clusterEnd, item.e);
      }
      if (cluster.length) flush();
      byDay.set(day.weekday, placed);
    }
    return byDay;
  });

  /** Today's weekday and the position of the current time, when it falls inside the grid. */
  protected readonly nowLine = computed(() => {
    const now = this.now();
    const weekday = ((now.getDay() + 6) % 7) + 1;
    const m = now.getHours() * 60 + now.getMinutes();
    const { start, end } = this.range();
    if (m < start || m > end) return { weekday, top: null as number | null };
    return { weekday, top: ((m - start) / 60) * HOUR_PX };
  });

  constructor() {
    const timer = setInterval(() => this.now.set(new Date()), 60_000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  protected linkOf(block: WeekBlock): unknown[] | string | null {
    return block.link ?? null;
  }
}
