import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { Compared } from '../../../core/api/rector.models';
import { localeTag, translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatSigned } from '../../format/format';

const fmt = (digits: number) => (n: number) =>
  new Intl.NumberFormat(localeTag(), { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(n);

/**
 * Change against the previous period. Arrow + signed text + "vs <period>", so
 * the meaning never depends on color. `goodWhen` says which direction is good
 * (deserción going up is bad).
 */
@Component({
  selector: 'app-delta',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    @if (text(); as t) {
      <span class="delta" [attr.data-tone]="tone()">
        <svg viewBox="0 0 12 12" aria-hidden="true">
          @if (direction() === 'up') {
            <path d="M6 10V2M2.5 5.5 6 2l3.5 3.5" />
          } @else if (direction() === 'down') {
            <path d="M6 2v8M2.5 6.5 6 10l3.5-3.5" />
          } @else {
            <path d="M2 6h8" />
          }
        </svg>
        <span>{{ t }}</span>
        @if (against()) {
          <span class="against">{{ 'ui.vs' | t: { period: against() ?? '' } }}</span>
        }
      </span>
    } @else {
      <span class="delta" data-tone="none">{{ 'ui.noPrevious' | t }}</span>
    }
  `,
  styles: `
    :host {
      display: inline-flex;
    }
    .delta {
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 0.3rem;
      font-size: 0.8125rem;
      font-variant-numeric: tabular-nums;
      color: var(--text-3);
    }
    svg {
      width: 0.75rem;
      height: 0.75rem;
      fill: none;
      stroke: currentColor;
      stroke-width: 1.6;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
    [data-tone='good'] {
      color: var(--success);
    }
    [data-tone='bad'] {
      color: var(--danger);
    }
    [data-tone='flat'] {
      color: var(--text-2);
    }
    .against {
      color: var(--text-3);
      white-space: nowrap;
    }
  `,
})
export class Delta {
  readonly value = input.required<Compared>();
  readonly goodWhen = input<'up' | 'down' | 'neutral'>('up');
  readonly against = input<string | null>(null);

  protected readonly direction = computed(() => {
    const change = this.value().change;
    if (change === null || change === 0) return 'flat';
    return change > 0 ? 'up' : 'down';
  });

  protected readonly tone = computed(() => {
    const dir = this.direction();
    if (dir === 'flat' || this.goodWhen() === 'neutral') return 'flat';
    return (dir === 'up') === (this.goodWhen() === 'up') ? 'good' : 'bad';
  });

  protected readonly text = computed(() => {
    const { change, changeKind } = this.value();
    if (change === null) return null;
    if (changeKind === 'percent') return `${formatSigned(change, fmt(1))} %`;
    if (changeKind === 'points') return `${formatSigned(change, fmt(1))} ${translate('ui.pts')}`;
    return formatSigned(change, fmt(2));
  });
}
