import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { RectorApi } from '../../../core/api/rector-api.service';
import { PROGRAM_LEVELS, PROGRAM_MODALITIES, PROGRAM_SHIFTS } from '../../../core/api/rector.models';
import { AuthService, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { Delta } from '../../../shared/ui/delta/delta';

@Component({
  selector: 'app-programs',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, FormsModule, Delta, TranslatePipe],
  templateUrl: './programs.html',
})
export class Programs {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  protected readonly auth = inject(AuthService);
  protected readonly base = injectWorkspaceBase();
  protected readonly canManage = computed(() => this.auth.can('programs.manage'));

  protected readonly facultyId = signal<string>('');
  protected readonly faculties = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.faculties(params),
  });
  protected readonly programs = rxResource({
    params: () => (this.periods.selected() ? { period: this.periods.selected()!, faculty: this.facultyId() } : undefined),
    stream: ({ params }) => this.api.programs(params.period, params.faculty || null),
  });

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;

  // New program: it belongs to a faculty, so that is the first thing to choose.
  protected readonly levels = PROGRAM_LEVELS;
  protected readonly modalities = PROGRAM_MODALITIES;
  protected readonly shifts = PROGRAM_SHIFTS;
  protected readonly creating = signal(false);
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly created = signal<{ id: string; name: string } | null>(null);
  protected newFacultyId = '';
  protected newName = '';
  protected newDuration = 10;
  protected newLevel = 'pregrado';
  protected newModality = 'presencial';
  protected newShift = 'diurna';

  protected openCreate(): void {
    this.newFacultyId = this.facultyId();
    this.error.set(null);
    this.created.set(null);
    this.creating.set(true);
  }

  protected create(): void {
    const name = this.newName.trim();
    if (!this.newFacultyId) {
      this.error.set(translate('rect.prog.needFaculty'));
      return;
    }
    if (name.length < 3) {
      this.error.set(translate('rect.prog.needName'));
      return;
    }
    if (!this.newDuration || this.newDuration < 1 || this.newDuration > 14) {
      this.error.set(translate('rect.prog.badDuration'));
      return;
    }
    this.saving.set(true);
    this.error.set(null);
    this.api
      .createProgram(this.newFacultyId, {
        name,
        durationSemesters: Number(this.newDuration),
        level: this.newLevel,
        modality: this.newModality,
        shift: this.newShift,
      })
      .subscribe({
        next: (program) => {
          this.saving.set(false);
          this.creating.set(false);
          this.created.set({ id: program.id, name: program.name });
          this.newName = '';
          this.programs.reload();
        },
        error: (err) => {
          this.saving.set(false);
          this.error.set(apiMessage(err));
        },
      });
  }
}
