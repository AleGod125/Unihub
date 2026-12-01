import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { debounceTime } from 'rxjs';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { RectorApi } from '../../../core/api/rector-api.service';
import { PeriodService } from '../../../core/period/period.service';
import { RouterLink } from '@angular/router';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatInt } from '../../../shared/format/format';

const PER_PAGE = 25;

@Component({
  selector: 'app-students',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ContactActions, TranslatePipe],
  templateUrl: './students.html',
})
export class Students {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  protected readonly contact = inject(ContactService);
  protected readonly base = injectWorkspaceBase();

  protected readonly facultyId = signal('');
  protected readonly programId = signal('');
  protected readonly status = signal('activo');
  protected readonly query = signal('');
  protected readonly page = signal(1);
  private readonly debouncedQuery = toSignal(toObservable(this.query).pipe(debounceTime(250)), { initialValue: '' });

  protected readonly faculties = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.faculties(params),
  });
  protected readonly programs = rxResource({
    params: () => (this.periods.selected() ? { period: this.periods.selected()!, faculty: this.facultyId() } : undefined),
    stream: ({ params }) => this.api.programs(params.period, params.faculty || null),
  });
  protected readonly result = rxResource({
    params: () => ({
      facultyId: this.facultyId(),
      programId: this.programId(),
      status: this.status(),
      q: this.debouncedQuery(),
      page: this.page(),
      perPage: PER_PAGE,
    }),
    stream: ({ params }) => this.api.students(params),
  });

  protected readonly pages = computed(() => Math.max(1, Math.ceil((this.result.value()?.total ?? 0) / PER_PAGE)));
  protected readonly int = formatInt;
  protected readonly statusLabel: Record<string, string> = {
    activo: 'rect.status.activo',
    retirado: 'rect.status.retirado',
    graduado: 'rect.status.graduado',
    aplazado: 'rect.status.aplazado',
  };

  protected setFaculty(id: string): void {
    this.facultyId.set(id);
    this.programId.set('');
    this.page.set(1);
  }

  protected setFilter(signalRef: { set: (v: string) => void }, value: string): void {
    signalRef.set(value);
    this.page.set(1);
  }
}
