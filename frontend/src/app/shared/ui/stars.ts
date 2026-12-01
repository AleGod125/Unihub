import { ChangeDetectionStrategy, Component, computed, input } from '@angular/core';
import { RatingSummary } from '../../core/api/academic.models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { translate } from '../../core/i18n/i18n';
import { formatGrade } from '../format/format';

/** A professor's rating, honest about sample size: no average below the institution's minimum. */
@Component({
  selector: 'app-stars',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    @if (rating(); as r) {
      @if (r.enough && r.average !== null) {
        <span class="stars" [attr.aria-label]="label()">
          <span class="track" aria-hidden="true">
            <span class="fill" [style.width.%]="(r.average / 5) * 100"></span>
          </span>
          <strong>{{ grade(r.average) }}</strong>
          <small>{{ 'ui.ratings' | t: { count: r.count } }}</small>
        </span>
      } @else {
        <span class="insufficient">{{ 'ui.ratingInsufficient' | t: { count: r.count, min: r.minimum } }}</span>
      }
    } @else {
      <span class="insufficient">—</span>
    }
  `,
  styles: `
    :host {
      display: inline-flex;
    }
    .stars {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      white-space: nowrap;
    }
    .track {
      position: relative;
      width: 4.5rem;
      height: 0.875rem;
      --star: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M8 1.5l1.9 4 4.4.5-3.3 3 .9 4.4L8 11.2l-3.9 2.2.9-4.4-3.3-3 4.4-.5z'/%3E%3C/svg%3E");
      background: rgb(var(--ink-rgb) / 0.12);
      -webkit-mask: var(--star) left / 0.9rem 0.875rem repeat-x;
      mask: var(--star) left / 0.9rem 0.875rem repeat-x;
    }
    .fill {
      position: absolute;
      inset: 0 auto 0 0;
      background: var(--accent-bright);
    }
    strong {
      font-size: 0.8125rem;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
    }
    small,
    .insufficient {
      font-size: 0.75rem;
      color: var(--text-3);
    }
  `,
})
export class Stars {
  readonly rating = input<RatingSummary | null | undefined>(null);
  protected readonly grade = formatGrade;
  protected readonly label = computed(() => {
    const r = this.rating();
    return r?.average != null ? translate('ui.starsLabel', { grade: formatGrade(r.average), count: r.count }) : '';
  });
}
