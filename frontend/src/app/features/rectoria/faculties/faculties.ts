import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { RectorApi } from '../../../core/api/rector-api.service';
import { AuthService, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { Delta } from '../../../shared/ui/delta/delta';

@Component({
  selector: 'app-faculties',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, FormsModule, Delta, TranslatePipe],
  templateUrl: './faculties.html',
})
export class Faculties {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  protected readonly auth = inject(AuthService);
  protected readonly canManage = computed(() => this.auth.can('faculties.manage'));

  protected readonly faculties = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.faculties(params),
  });
  protected readonly maxStudents = computed(() =>
    Math.max(1, ...(this.faculties.value() ?? []).map((f) => f.metrics.students.value ?? 0)),
  );

  protected readonly creating = signal(false);
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly created = signal<string | null>(null);
  protected name = '';

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;

  protected readonly confirmDeleteId = signal<string | null>(null);
  protected readonly deleting = signal(false);
  protected readonly deleteError = signal<string | null>(null);

  protected deleteFaculty(id: string): void {
    this.deleting.set(true);
    this.deleteError.set(null);
    this.api.deleteFaculty(id).subscribe({
      next: () => {
        this.deleting.set(false);
        this.confirmDeleteId.set(null);
        this.faculties.reload();
      },
      error: (err) => {
        this.deleting.set(false);
        this.confirmDeleteId.set(null);
        this.deleteError.set(apiMessage(err));
      },
    });
  }

  protected toggleCreate(): void {
    this.creating.update((v) => !v);
    this.error.set(null);
  }

  protected create(): void {
    const name = this.name.trim();
    if (name.length < 3) {
      this.error.set(translate('rect.fac.needName'));
      return;
    }
    this.saving.set(true);
    this.error.set(null);
    this.api.createFaculty(name).subscribe({
      next: (faculty) => {
        this.saving.set(false);
        this.creating.set(false);
        this.created.set(faculty.name);
        this.name = '';
        this.faculties.reload();
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }
}
