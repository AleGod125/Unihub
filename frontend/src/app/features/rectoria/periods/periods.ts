import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { PeriodRow } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatDate, localIsoDate } from '../../../shared/format/format';

/** Academic periods: which one runs, and which one accepts enrolments. */
@Component({
  selector: 'app-periods',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    <section class="page" aria-labelledby="periods-title">
      <header class="page-header">
        <div>
          <h1 id="periods-title">{{ 'rect.periods.title' | t }}</h1>
          <p>{{ 'rect.periods.lead' | t }}</p>
        </div>
        @if (nextCode(); as code) {
          <button type="button" class="btn btn--light btn--small" (click)="create(code)">{{ 'rect.periods.create' | t: { code } }}</button>
        }
      </header>
      @if (message(); as m) { <p class="success-line" role="status">{{ m }}</p> }
      @if (error(); as e) { <p class="form-error" role="alert">{{ e }}</p> }
      <section class="panel">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th scope="col">{{ 'rect.periods.term' | t }}</th><th scope="col">{{ 'rect.periods.dates' | t }}</th><th scope="col">{{ 'rect.col.status' | t }}</th><th scope="col">{{ 'rect.periods.enrollment' | t }}</th><th scope="col"><span class="visually-hidden">{{ 'rect.col.actions' | t }}</span></th></tr></thead>
            <tbody>
              @for (p of ordered(); track p.id) {
                <tr>
                  <td><strong>{{ p.code }}</strong></td>
                  <td class="muted">{{ date(p.startsOn) }} – {{ date(p.endsOn) }}</td>
                  <td>
                    @if (p.isCurrent) { <span class="status" data-status="active">{{ 'rect.periods.current' | t }}</span> }
                    @else if (p.endsOn < today) { <span class="muted">{{ 'rect.periods.finished' | t }}</span> }
                    @else { <span class="muted">{{ 'rect.periods.upcoming' | t }}</span> }
                  </td>
                  <td>@if (p.enrollmentOpen) { <span class="status" data-status="done">{{ 'rect.periods.open' | t }}</span> } @else { <span class="muted">{{ 'rect.periods.closed' | t }}</span> }</td>
                  <td class="num">
                    @if (p.endsOn >= today) {
                      <button type="button" class="btn btn--small" [class.btn--accent]="!p.enrollmentOpen" [class.btn--ghost]="p.enrollmentOpen" [attr.aria-disabled]="busy() === p.code" (click)="toggle(p)">
                        {{ (p.enrollmentOpen ? 'rect.periods.closeEnrollment' : 'rect.periods.openEnrollment') | t }}
                      </button>
                    }
                  </td>
                </tr>
              }
            </tbody>
          </table>
        </div>
      </section>
    </section>
  `,
})
export class Periods {
  private readonly api = inject(AcademicApi);
  private readonly periodService = inject(PeriodService);
  protected readonly list = rxResource({ stream: () => this.api.periods() });
  protected readonly today = localIsoDate();
  protected readonly busy = signal<string | null>(null);
  protected readonly message = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected readonly date = formatDate;
  protected readonly ordered = computed(() => [...(this.list.value() ?? [])].sort((a, b) => b.startsOn.localeCompare(a.startsOn)));
  protected readonly nextCode = computed(() => {
    const latest = this.ordered()[0];
    if (!latest) return null;
    const [year, term] = latest.code.split('-').map(Number);
    return term === 1 ? `${year}-2` : `${year + 1}-1`;
  });

  protected toggle(p: PeriodRow): void {
    this.busy.set(p.code);
    this.error.set(null);
    this.api.setEnrollment(p.code, !p.enrollmentOpen).subscribe({
      next: (r) => {
        this.busy.set(null);
        this.message.set(translate(r.enrollmentOpen ? 'rect.periods.opened' : 'rect.periods.closedMsg', { code: r.code }));
        this.list.reload();
      },
      error: (err) => {
        this.busy.set(null);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected create(code: string): void {
    this.api.createPeriod(code).subscribe({
      next: () => {
        this.message.set(translate('rect.periods.created', { code }));
        this.list.reload();
        this.periodService.periods.set([]);
        this.periodService.load();
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }
}
