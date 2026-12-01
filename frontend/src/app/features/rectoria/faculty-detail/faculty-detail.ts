import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { RectorApi } from '../../../core/api/rector-api.service';
import { DeanCandidate, PROGRAM_LEVELS, PROGRAM_MODALITIES, PROGRAM_SHIFTS } from '../../../core/api/rector.models';
import { AuthService, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { Delta } from '../../../shared/ui/delta/delta';
import { KpiCard } from '../../../shared/ui/kpi-card/kpi-card';
import { LineChart } from '../../../shared/ui/line-chart/line-chart';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { evolutionCharts } from '../shared';

const DEGREE: Record<string, string> = {
  doctorado: 'rect.degree.doctorado',
  maestria: 'rect.degree.maestria',
  especializacion: 'rect.degree.especializacion',
  pregrado: 'rect.degree.pregrado',
};

@Component({
  selector: 'app-faculty-detail',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, FormsModule, KpiCard, LineChart, Delta, ContactActions, TranslatePipe],
  templateUrl: './faculty-detail.html',
})
export class FacultyDetail {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  private readonly router = inject(Router);
  protected readonly auth = inject(AuthService);
  protected readonly contact = inject(ContactService);
  protected readonly canManage = computed(() => this.auth.can('faculties.manage'));
  protected readonly canAssignDean = computed(() => this.auth.can('deans.assign'));
  protected readonly canManagePeople = computed(() => this.auth.can('people.manage'));
  protected readonly base = injectWorkspaceBase();
  protected readonly canManagePrograms = computed(() => this.auth.can('programs.manage'));
  readonly id = input.required<string>();

  protected readonly levels = PROGRAM_LEVELS;
  protected readonly modalities = PROGRAM_MODALITIES;
  protected readonly shifts = PROGRAM_SHIFTS;

  protected readonly data = rxResource({
    params: () => (this.periods.selected() ? { id: this.id(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.facultyOverview(params.id, params.period),
  });
  protected readonly charts = computed(() => evolutionCharts(this.data.value()?.evolution ?? []));

  // Dean appointment
  protected readonly choosingDean = signal(false);
  protected readonly candidates = signal<DeanCandidate[]>([]);
  protected readonly candidateQuery = signal('');
  protected readonly filteredCandidates = computed(() => {
    const q = this.candidateQuery().trim().toLowerCase();
    const list = this.candidates();
    return (q ? list.filter((c) => `${c.name} ${c.email}`.toLowerCase().includes(q)) : list).slice(0, 40);
  });
  protected selectedCandidate = '';
  protected readonly deanError = signal<string | null>(null);
  protected readonly deanSaving = signal(false);
  protected readonly deanSaved = signal<string | null>(null);

  // Fire the dean
  protected readonly confirmFireUserId = signal<string | null>(null);
  protected readonly firing = signal(false);
  protected readonly fireError = signal<string | null>(null);
  protected readonly fired = signal<string | null>(null);

  // Edit
  protected readonly editing = signal(false);
  protected editName = '';
  protected editCode = '';
  protected editActive = true;
  protected readonly editError = signal<string | null>(null);

  // Delete
  protected readonly confirmingDelete = signal(false);
  protected readonly deleteBusy = signal(false);
  protected readonly deleteError = signal<string | null>(null);

  // Program create
  protected readonly creatingProgram = signal(false);
  protected readonly programSaving = signal(false);
  protected readonly programError = signal<string | null>(null);
  protected readonly programCreated = signal<string | null>(null);
  protected newProgramName = '';
  protected newProgramDuration = 10;
  protected newProgramLevel = 'pregrado';
  protected newProgramModality = 'presencial';
  protected newProgramShift = 'diurna';

  // Program delete
  protected readonly confirmDeleteProgramId = signal<string | null>(null);
  protected readonly programDeleting = signal(false);
  protected readonly programDeleteError = signal<string | null>(null);

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly degree = (d: string) => (DEGREE[d] ? translate(DEGREE[d]) : d);

  protected openDean(): void {
    this.choosingDean.set(true);
    this.deanError.set(null);
    this.deanSaved.set(null);
    this.api.deanCandidates(this.id()).subscribe({
      next: (list) => this.candidates.set(list),
      error: (err) => this.deanError.set(apiMessage(err)),
    });
  }

  protected assignDean(): void {
    if (!this.selectedCandidate) {
      this.deanError.set(translate('rect.fd.pickProfessor'));
      return;
    }
    this.deanSaving.set(true);
    this.api.assignDean(this.id(), this.selectedCandidate).subscribe({
      next: ({ dean }) => {
        this.deanSaving.set(false);
        this.choosingDean.set(false);
        this.deanSaved.set(translate('rect.fd.deanNow', { name: dean.name }));
        this.selectedCandidate = '';
        this.data.reload();
      },
      error: (err) => {
        this.deanSaving.set(false);
        this.deanError.set(apiMessage(err));
      },
    });
  }

  protected fire(userId: string, name: string): void {
    this.firing.set(true);
    this.fireError.set(null);
    this.api.deactivatePerson(userId).subscribe({
      next: () => {
        this.firing.set(false);
        this.confirmFireUserId.set(null);
        this.fired.set(translate('rect.fd.fired', { name }));
        this.data.reload();
      },
      error: (err) => {
        this.firing.set(false);
        this.fireError.set(apiMessage(err));
      },
    });
  }

  protected startEdit(): void {
    const f = this.data.value()?.faculty;
    if (!f) return;
    this.editName = f.name;
    this.editCode = f.code;
    this.editActive = f.isActive;
    this.editError.set(null);
    this.editing.set(true);
  }

  protected saveEdit(): void {
    this.api.updateFaculty(this.id(), { name: this.editName.trim(), code: this.editCode.trim(), isActive: this.editActive }).subscribe({
      next: () => {
        this.editing.set(false);
        this.data.reload();
      },
      error: (err) => this.editError.set(apiMessage(err)),
    });
  }

  protected deleteFaculty(): void {
    this.deleteBusy.set(true);
    this.deleteError.set(null);
    this.api.deleteFaculty(this.id()).subscribe({
      next: () => this.router.navigateByUrl('/rectoria/facultades'),
      error: (err) => {
        this.deleteBusy.set(false);
        this.deleteError.set(apiMessage(err));
      },
    });
  }

  protected toggleCreateProgram(): void {
    this.creatingProgram.update((v) => !v);
    this.programError.set(null);
  }

  protected createProgram(): void {
    const name = this.newProgramName.trim();
    if (name.length < 3) {
      this.programError.set(translate('rect.prog.needName'));
      return;
    }
    if (!this.newProgramDuration || this.newProgramDuration < 1 || this.newProgramDuration > 14) {
      this.programError.set(translate('rect.prog.badDuration'));
      return;
    }
    this.programSaving.set(true);
    this.programError.set(null);
    this.api
      .createProgram(this.id(), {
        name,
        durationSemesters: Number(this.newProgramDuration),
        level: this.newProgramLevel,
        modality: this.newProgramModality,
        shift: this.newProgramShift,
      })
      .subscribe({
        next: (program) => {
          this.programSaving.set(false);
          this.creatingProgram.set(false);
          this.programCreated.set(program.name);
          this.newProgramName = '';
          this.data.reload();
        },
        error: (err) => {
          this.programSaving.set(false);
          this.programError.set(apiMessage(err));
        },
      });
  }

  protected deleteProgram(id: string): void {
    this.programDeleting.set(true);
    this.programDeleteError.set(null);
    this.api.deleteProgram(id).subscribe({
      next: () => {
        this.programDeleting.set(false);
        this.confirmDeleteProgramId.set(null);
        this.data.reload();
      },
      error: (err) => {
        this.programDeleting.set(false);
        this.confirmDeleteProgramId.set(null);
        this.programDeleteError.set(apiMessage(err));
      },
    });
  }
}
