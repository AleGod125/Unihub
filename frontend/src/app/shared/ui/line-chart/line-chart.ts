import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  input,
  signal,
} from '@angular/core';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

export interface ChartSeries {
  name: string;
  /** CSS color, normally a --series-* variable. */
  color: string;
  values: (number | null)[];
}

const HEIGHT = 180;

/**
 * Rounds up to a round number × 10^k so axis ticks read cleanly. The steps are
 * close together on purpose: a coarser ladder sends a maximum of 5.302 all the
 * way to 10.000 and leaves half the plot empty.
 */
function niceCeil(value: number): number {
  const exponent = Math.floor(Math.log10(value));
  const base = 10 ** exponent;
  const step = [1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((m) => m * base >= value) ?? 10;
  return step * base;
}
const PAD = { top: 16, right: 16, bottom: 28, left: 56 };

/**
 * Line chart over periods. One y-axis, thin 2px lines, ≥8px markers, recessive
 * grid, crosshair + tooltip on hover/focus, legend when there are two series,
 * and a visually hidden table for screen readers.
 */
@Component({
  selector: 'app-line-chart',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    <figure>
      @if (series().length > 1) {
        <ul class="legend" aria-hidden="true">
          @for (s of series(); track s.name) {
            <li><span class="swatch" [style.background]="s.color"></span>{{ s.name }}</li>
          }
        </ul>
      }
      <div
        class="plot"
        tabindex="0"
        role="img"
        [attr.aria-label]="label()"
        (pointermove)="onPointer($event)"
        (pointerleave)="hover.set(null)"
        (focus)="hover.set(labels().length - 1)"
        (blur)="hover.set(null)"
        (keydown)="onKey($event)"
      >
        <svg [attr.width]="width()" [attr.height]="height" aria-hidden="true">
          @for (tick of ticks(); track tick.value) {
            <line class="grid" [attr.x1]="pad.left" [attr.x2]="width() - pad.right" [attr.y1]="tick.y" [attr.y2]="tick.y" />
            <text class="axis" [attr.x]="pad.left - 8" [attr.y]="tick.y" text-anchor="end" dominant-baseline="middle">
              {{ format()(tick.value) }}
            </text>
          }
          @for (l of labels(); track l; let i = $index) {
            <text class="axis" [attr.x]="x(i)" [attr.y]="height - 8" text-anchor="middle">{{ l }}</text>
          }
          @if (hover() !== null) {
            <line class="crosshair" [attr.x1]="x(hover()!)" [attr.x2]="x(hover()!)" [attr.y1]="pad.top" [attr.y2]="height - pad.bottom" />
          }
          @for (s of series(); track s.name) {
            <path class="line" [class.draw-in]="drawIn()" pathLength="1" [attr.d]="path(s.values)" [attr.stroke]="s.color" />
            @for (v of s.values; track $index; let i = $index) {
              @if (v !== null) {
                <circle
                  class="dot"
                  [class.draw-in]="drawIn()"
                  [style.--i]="i"
                  [class.is-active]="hover() === i"
                  [attr.cx]="x(i)"
                  [attr.cy]="y(v)"
                  [attr.r]="hover() === i ? 5 : 4"
                  [attr.fill]="s.color"
                />
              }
            }
          }
        </svg>
        @if (hover() !== null) {
          <div class="tooltip" [style.left.px]="x(hover()!)" [class.flip]="x(hover()!) > width() - 150">
            <p class="tooltip-title">{{ labels()[hover()!] }}</p>
            @for (s of series(); track s.name) {
              <p class="tooltip-row">
                <span class="swatch" [style.background]="s.color"></span>
                <span>{{ s.name }}</span>
                <strong>{{ s.values[hover()!] === null ? '—' : format()(s.values[hover()!]!) }}</strong>
              </p>
            }
          </div>
        }
      </div>
      <table class="visually-hidden">
        <caption>{{ label() }}</caption>
        <thead>
          <tr>
            <th scope="col">{{ 'ui.period' | t }}</th>
            @for (s of series(); track s.name) {
              <th scope="col">{{ s.name }}</th>
            }
          </tr>
        </thead>
        <tbody>
          @for (l of labels(); track l; let i = $index) {
            <tr>
              <th scope="row">{{ l }}</th>
              @for (s of series(); track s.name) {
                <td>{{ s.values[i] === null ? '—' : format()(s.values[i]!) }}</td>
              }
            </tr>
          }
        </tbody>
      </table>
    </figure>
  `,
  styles: `
    :host {
      display: block;
    }
    figure {
      margin: 0;
    }
    .plot {
      position: relative;
      border-radius: 6px;
      outline: none;

      &:focus-visible {
        box-shadow: 0 0 0 2px var(--accent-bright);
      }
    }
    svg {
      display: block;
      overflow: visible;
    }
    .grid {
      stroke: var(--border);
      stroke-width: 1;
    }
    .crosshair {
      stroke: var(--border-strong);
      stroke-width: 1;
    }
    .axis {
      font-size: 11px;
      fill: var(--text-3);
      font-variant-numeric: tabular-nums;
    }
    .line {
      fill: none;
      stroke-width: 2;
      stroke-linejoin: round;
      stroke-linecap: round;
    }
    .dot {
      stroke: var(--bg-raised);
      stroke-width: 2;
      transition: r 120ms var(--ease);
    }
    // Opt-in: only the first-run preview draws itself. Real pages stay still.
    .line.draw-in {
      stroke-dasharray: 1;
      animation: draw-line 900ms var(--ease) 160ms both;
    }
    .dot.draw-in {
      // fill-box so the dot scales from its own centre, not the SVG origin.
      transform-box: fill-box;
      transform-origin: center;
      animation: dot-in 240ms var(--ease) calc(320ms + var(--i) * 110ms) both;
    }
    @keyframes draw-line {
      from {
        stroke-dashoffset: 1;
      }
      to {
        stroke-dashoffset: 0;
      }
    }
    @keyframes dot-in {
      from {
        opacity: 0;
        transform: scale(0.4);
      }
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 0.25rem 1rem;
      margin-bottom: 0.5rem;
      font-size: 0.8125rem;
      color: var(--text-2);

      li {
        display: inline-flex;
        align-items: center;
        gap: 0.4rem;
      }
    }
    .swatch {
      display: inline-block;
      width: 0.625rem;
      height: 0.625rem;
      border-radius: 2px;
    }
    .tooltip {
      position: absolute;
      top: 0;
      z-index: 2;
      min-width: 9rem;
      padding: 0.5rem 0.625rem;
      border: 1px solid var(--border-strong);
      border-radius: 8px;
      background: var(--panel);
      box-shadow: 0 12px 30px -12px rgb(var(--shadow-rgb) / 0.8);
      transform: translateX(12px);
      pointer-events: none;

      &.flip {
        transform: translateX(calc(-100% - 12px));
      }
    }
    .tooltip-title {
      margin-bottom: 0.25rem;
      font-size: 0.75rem;
      color: var(--text-3);
    }
    .tooltip-row {
      display: flex;
      align-items: center;
      gap: 0.4rem;
      font-size: 0.8125rem;
      color: var(--text-2);
      white-space: nowrap;

      strong {
        margin-left: auto;
        padding-left: 0.75rem;
        font-weight: 600;
        color: var(--text);
        font-variant-numeric: tabular-nums;
      }
    }
  `,
})
export class LineChart {
  readonly label = input.required<string>();
  readonly labels = input.required<string[]>();
  readonly series = input.required<ChartSeries[]>();
  readonly format = input<(n: number) => string>((n) => String(n));
  /** Force the y-axis to include zero (counts) or let it fit the data (rates, grades). */
  readonly fromZero = input(false);
  /** Smallest visible range, so tiny variations are not drawn as cliffs (e.g. 0.5 for grades). */
  readonly minSpan = input(0);
  /** Draws the line on first paint. Only the first-run preview uses it; operating pages stay still. */
  readonly drawIn = input(false);

  protected readonly height = HEIGHT;
  protected readonly pad = PAD;
  protected readonly width = signal(480);
  protected readonly hover = signal<number | null>(null);

  private readonly domain = computed(() => {
    const values = this.series().flatMap((s) => s.values.filter((v): v is number => v !== null));
    if (!values.length) return { min: 0, max: 1 };
    let min = Math.min(...values);
    let max = Math.max(...values);
    if (this.fromZero()) {
      return { min: 0, max: niceCeil(max * 1.1 || 1) };
    }
    const span = Math.max(max - min, this.minSpan(), Math.abs(max) * 0.02 || 1);
    const middle = (max + min) / 2;
    min = middle - span * 0.65;
    max = middle + span * 0.65;
    return { min, max };
  });

  protected readonly ticks = computed(() => {
    const { min, max } = this.domain();
    return [0, 0.5, 1].map((t) => {
      const value = min + (max - min) * t;
      return { value, y: this.y(value) };
    });
  });

  constructor() {
    const host = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      const observer = new ResizeObserver(([entry]) => {
        if (entry) this.width.set(Math.max(240, Math.floor(entry.contentRect.width)));
      });
      observer.observe(host);
      destroyRef.onDestroy(() => observer.disconnect());
    });
  }

  protected x(i: number): number {
    const n = this.labels().length;
    const inner = this.width() - PAD.left - PAD.right;
    return PAD.left + (n <= 1 ? inner / 2 : (inner * i) / (n - 1));
  }

  protected y(value: number): number {
    const { min, max } = this.domain();
    const inner = HEIGHT - PAD.top - PAD.bottom;
    return PAD.top + inner * (1 - (value - min) / (max - min));
  }

  protected path(values: (number | null)[]): string {
    let d = '';
    let pen = false;
    values.forEach((v, i) => {
      if (v === null) {
        pen = false;
        return;
      }
      d += `${pen ? 'L' : 'M'}${this.x(i).toFixed(1)},${this.y(v).toFixed(1)}`;
      pen = true;
    });
    return d;
  }

  protected onPointer(event: PointerEvent): void {
    const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
    const px = event.clientX - rect.left;
    let best = 0;
    let bestDistance = Infinity;
    this.labels().forEach((_, i) => {
      const distance = Math.abs(this.x(i) - px);
      if (distance < bestDistance) {
        best = i;
        bestDistance = distance;
      }
    });
    this.hover.set(best);
  }

  protected onKey(event: KeyboardEvent): void {
    const last = this.labels().length - 1;
    const current = this.hover() ?? last;
    if (event.key === 'ArrowLeft') this.hover.set(Math.max(0, current - 1));
    else if (event.key === 'ArrowRight') this.hover.set(Math.min(last, current + 1));
    else return;
    event.preventDefault();
  }
}
