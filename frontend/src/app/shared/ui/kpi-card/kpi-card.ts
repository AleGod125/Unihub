import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { Compared } from '../../../core/api/rector.models';
import { Delta } from '../delta/delta';

/** One indicator: label, headline value, change vs previous period, optional hint. */
@Component({
  selector: 'app-kpi-card',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [Delta],
  template: `
    <p class="label">{{ label() }}</p>
    <p class="value">
      {{ value() }}
      @if (unit()) {
        <span class="unit">{{ unit() }}</span>
      }
    </p>
    @if (compared(); as c) {
      <app-delta [value]="c" [goodWhen]="goodWhen()" [against]="against()" />
    }
    @if (hint()) {
      <p class="hint">{{ hint() }}</p>
    }
  `,
  styles: `
    :host {
      display: grid;
      align-content: start;
      gap: 0.375rem;
      min-width: 0;
      padding: 1.125rem 1.25rem;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--bg-raised);
    }
    .label {
      font-size: 0.8125rem;
      font-weight: 500;
      color: var(--text-3);
    }
    .value {
      font-size: clamp(1.375rem, 1rem + 1.6vw, 1.75rem);
      font-weight: 600;
      line-height: 1.15;
      letter-spacing: -0.03em;
      font-variant-numeric: tabular-nums;
    }
    .unit {
      margin-left: 0.15em;
      font-size: 0.875rem;
      font-weight: 500;
      letter-spacing: 0;
      color: var(--text-3);
    }
    .hint {
      font-size: 0.75rem;
      color: var(--text-3);
    }
  `,
})
export class KpiCard {
  readonly label = input.required<string>();
  readonly value = input.required<string>();
  readonly unit = input<string | null>(null);
  readonly compared = input<Compared | null>(null);
  readonly goodWhen = input<'up' | 'down' | 'neutral'>('up');
  readonly against = input<string | null>(null);
  readonly hint = input<string | null>(null);
}

