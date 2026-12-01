import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { AlertReason } from '../../../core/api/academic.models';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

/** The reasons behind an academic alert, each with its measured value and threshold. */
@Component({
  selector: 'app-alert-reasons',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    <ul class="reasons">
      @for (r of reasons(); track r.kind) {
        <li [attr.data-kind]="r.kind"><strong>{{ 'acad.reason.' + r.kind | t }}</strong> {{ r.text }}</li>
      }
    </ul>
  `,
  styles: `
    .reasons {
      display: flex;
      flex-wrap: wrap;
      gap: 0.375rem;
      list-style: none;
    }
    li {
      padding: 0.25rem 0.5rem;
      border-radius: 6px;
      background: rgb(var(--danger-rgb) / 0.08);
      box-shadow: inset 0 0 0 1px rgb(var(--danger-rgb) / 0.22);
      font-size: 0.75rem;
      color: var(--text-2);
    }
    strong {
      font-weight: 600;
      color: var(--text);
      margin-right: 0.25rem;
    }
  `,
})
export class AlertReasons {
  readonly reasons = input.required<AlertReason[]>();
}
