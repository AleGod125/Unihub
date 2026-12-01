import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

/** The two steps of enrolling: validate the semester, then pick subjects and schedule. */
@Component({
  selector: 'app-enrollment-steps',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  template: `
    <nav class="steps" [attr.aria-label]="'est.prog.steps' | t">
      <ol>
        <li>
          <a routerLink="/estudiante/matricula" [attr.aria-current]="current() === 1 ? 'step' : null" [class.is-current]="current() === 1">
            <span class="n" aria-hidden="true">1</span>{{ 'est.prog.step1' | t }}
          </a>
        </li>
        <li>
          <a routerLink="/estudiante/matricula/asignaturas" [attr.aria-current]="current() === 2 ? 'step' : null" [class.is-current]="current() === 2">
            <span class="n" aria-hidden="true">2</span>{{ 'est.prog.step2' | t }}
          </a>
        </li>
      </ol>
    </nav>
  `,
  styles: `
    ol {
      display: flex;
      flex-wrap: wrap;
      gap: 0.5rem;
      list-style: none;
    }

    a {
      display: inline-flex;
      align-items: center;
      gap: 0.5rem;
      min-height: 2.25rem;
      padding: 0 0.875rem 0 0.5rem;
      border: 1px solid var(--border);
      border-radius: 999px;
      background: var(--bg-raised);
      font-size: 0.8125rem;
      font-weight: 500;
      color: var(--text-2);
      text-decoration: none;
      transition:
        border-color 160ms var(--ease),
        background-color 160ms var(--ease),
        color 160ms var(--ease);

      &:hover {
        border-color: var(--border-strong);
        color: var(--text);
      }

      &.is-current {
        border-color: rgb(var(--accent-bright-rgb) / 0.55);
        background: var(--accent-soft);
        color: var(--text);
      }
    }

    .n {
      display: grid;
      place-items: center;
      width: 1.375rem;
      height: 1.375rem;
      border-radius: 50%;
      background: rgb(var(--ink-rgb) / 0.08);
      font-size: 0.6875rem;
      font-weight: 700;
      font-variant-numeric: tabular-nums;
    }

    .is-current .n {
      background: var(--btn-bg);
      color: #fff;
    }
  `,
})
export class EnrollmentSteps {
  readonly current = input.required<1 | 2>();
}
