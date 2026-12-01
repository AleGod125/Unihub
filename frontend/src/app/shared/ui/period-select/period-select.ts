import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';

@Component({
  selector: 'app-period-select',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    <label class="field-inline">
      <span>{{ 'ui.period' | t }}</span>
      <select class="select" [value]="periods.selected()" (change)="periods.selected.set($any($event.target).value)">
        @for (p of reversed(); track p.code) {
          <option [value]="p.code" [selected]="p.code === periods.selected()">
            {{ p.isCurrent ? ('ui.periodCurrent' | t: { code: p.code }) : p.code }}
          </option>
        }
      </select>
    </label>
  `,
  styles: `
    .field-inline {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      font-size: 0.8125rem;
      color: var(--text-3);
    }
  `,
})
export class PeriodSelect {
  protected readonly periods = inject(PeriodService);

  protected reversed() {
    return [...this.periods.periods()].reverse().filter((p) => p.hasData || p.isCurrent);
  }
}
