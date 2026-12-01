import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { rxResource, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { debounceTime } from 'rxjs';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatInt } from '../../../shared/format/format';
import { Stars } from '../../../shared/ui/stars';

/** Professors within the caller's scope: load this period and how their students rate them. */
@Component({
  selector: 'app-professors',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, Stars, ContactActions, TranslatePipe],
  templateUrl: './professors.html',
})
export class Professors {
  private readonly api = inject(AcademicApi);
  private readonly periods = inject(PeriodService);
  protected readonly contact = inject(ContactService);
  protected readonly base = injectWorkspaceBase();
  protected readonly query = signal('');
  private readonly q = toSignal(toObservable(this.query).pipe(debounceTime(250)), { initialValue: '' });

  protected readonly rows = rxResource({
    params: () => (this.periods.selected() ? { period: this.periods.selected()!, q: this.q() } : undefined),
    stream: ({ params }) => this.api.professorsReport(params.period, { q: params.q }),
  });
  protected readonly int = formatInt;
}
