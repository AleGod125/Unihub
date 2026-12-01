import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { RectorApi } from '../../../core/api/rector-api.service';
import { Curriculum, DirectorCandidate } from '../../../core/api/rector.models';
import { AuthService, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatCop, formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { ContactService } from '../../../core/workspace/contact';
import { KpiCard } from '../../../shared/ui/kpi-card/kpi-card';
import { LineChart } from '../../../shared/ui/line-chart/line-chart';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { evolutionCharts } from '../shared';

const GROUP_STATUS: Record<string, string> = { borrador: 'rect.pd.st.borrador', publicado: 'rect.pd.st.publicado', cerrado: 'rect.pd.st.cerrado' };
const MODALITY: Record<string, string> = { presencial: 'rect.modality.presencial', virtual: 'rect.modality.virtual', hibrida: 'rect.modality.hibrida' };
const DEGREE: Record<string, string> = {
  doctorado: 'rect.degree.doctorado',
  maestria: 'rect.degree.maestria',
  especializacion: 'rect.degree.especializacion',
  pregrado: 'rect.degree.pregrado',
};

@Component({
  selector: 'app-program-detail',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, FormsModule, KpiCard, LineChart, ContactActions, TranslatePipe],
  templateUrl: './program-detail.html',
  styleUrl: './program-detail.scss',
})
export class ProgramDetail {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  protected readonly auth = inject(AuthService);
  protected readonly contact = inject(ContactService);
  readonly id = input.required<string>();
  protected readonly base = injectWorkspaceBase();

  protected readonly data = rxResource({
    params: () => (this.periods.selected() ? { id: this.id(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.programOverview(params.id, params.period),
  });
  protected readonly curriculum = rxResource({
    params: () => this.id(),
    stream: ({ params }) => this.api.curriculum(params),
  });
  /** Local copy so edits show immediately. */
  protected readonly edited = signal<Curriculum | null>(null);
  protected readonly pensum = computed(() => this.edited() ?? this.curriculum.value() ?? null);
  protected readonly charts = computed(() => evolutionCharts(this.data.value()?.evolution ?? []));
  protected readonly canEdit = computed(() => this.auth.can('curriculum.manage'));
  protected readonly canEditTuition = computed(() => this.auth.can('finance.manage'));
  protected readonly canAssignDirector = computed(() => this.auth.can('directors.assign'));
  protected readonly canManagePeople = computed(() => this.auth.can('people.manage'));

  // Director appointment
  protected readonly choosingDirector = signal(false);
  protected readonly directorCandidates = signal<DirectorCandidate[]>([]);
  protected readonly directorQuery = signal('');
  protected readonly filteredDirectorCandidates = computed(() => {
    const q = this.directorQuery().trim().toLowerCase();
    const list = this.directorCandidates();
    return (q ? list.filter((c) => `${c.name} ${c.email}`.toLowerCase().includes(q)) : list).slice(0, 40);
  });
  protected selectedDirectorCandidate = '';
  protected readonly directorError = signal<string | null>(null);
  protected readonly directorSaving = signal(false);
  protected readonly directorSaved = signal<string | null>(null);

  // Fire (decano/director/profesor)
  protected readonly confirmFireUserId = signal<string | null>(null);
  protected readonly firing = signal(false);
  protected readonly fireError = signal<string | null>(null);
  protected readonly fired = signal<string | null>(null);

  protected readonly tuition = rxResource({
    params: () => (this.canEditTuition() && this.periods.selected() ? { id: this.id(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.getTuition(params.id, params.period),
  });
  protected readonly editingTuition = signal(false);
  protected tuitionAmount = 0;
  protected readonly tuitionError = signal<string | null>(null);
  protected readonly tuitionSaving = signal(false);
  protected readonly tuitionSaved = signal(false);

  protected readonly adding = signal(false);
  protected newLevel = 1;
  protected newName = '';
  protected newCredits = 3;
  protected newRequired = true;
  protected readonly formError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly confirmRemove = signal<string | null>(null);

  // Subject report: who teaches it this period, when, and how many students are in each group.
  protected readonly selectedSubjectId = signal<string | null>(null);
  protected readonly subjectOverview = rxResource({
    params: () =>
      this.selectedSubjectId() && this.periods.selected()
        ? { subjectId: this.selectedSubjectId()!, period: this.periods.selected()! }
        : undefined,
    stream: ({ params }) => this.api.subjectOverview(this.id(), params.subjectId, params.period),
  });
  protected readonly groupStatus = GROUP_STATUS;
  protected readonly modality = MODALITY;

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly cop = formatCop;
  protected readonly degree = (d: string) => (DEGREE[d] ? translate(DEGREE[d]) : d);

  protected toggleSubject(subjectId: string): void {
    this.selectedSubjectId.set(this.selectedSubjectId() === subjectId ? null : subjectId);
  }

  protected startEditTuition(): void {
    this.tuitionAmount = this.tuition.value()?.amount ?? 0;
    this.tuitionError.set(null);
    this.tuitionSaved.set(false);
    this.editingTuition.set(true);
  }

  protected saveTuition(): void {
    const period = this.periods.selected();
    if (!period) return;
    if (this.tuitionAmount < 0) {
      this.tuitionError.set(translate('rect.pd.negative'));
      return;
    }
    this.tuitionSaving.set(true);
    this.tuitionError.set(null);
    this.api.setTuition(this.id(), period, Math.round(this.tuitionAmount)).subscribe({
      next: () => {
        this.tuitionSaving.set(false);
        this.editingTuition.set(false);
        this.tuitionSaved.set(true);
        this.tuition.reload();
      },
      error: (err) => {
        this.tuitionSaving.set(false);
        this.tuitionError.set(apiMessage(err));
      },
    });
  }

  protected add(): void {
    const name = this.newName.trim();
    if (name.length < 3) {
      this.formError.set(translate('rect.pd.needSubjectName'));
      return;
    }
    if (!this.newCredits || this.newCredits < 1 || this.newCredits > 12) {
      this.formError.set(translate('rect.pd.badCredits'));
      return;
    }
    this.saving.set(true);
    this.formError.set(null);
    this.api.addToCurriculum(this.id(), { level: Number(this.newLevel), name, credits: Number(this.newCredits), isRequired: this.newRequired }).subscribe({
      next: (c) => {
        this.edited.set(c);
        this.saving.set(false);
        this.newName = '';
      },
      error: (err) => {
        this.saving.set(false);
        this.formError.set(apiMessage(err));
      },
    });
  }

  protected remove(entryId: string): void {
    this.api.removeFromCurriculum(this.id(), entryId).subscribe({
      next: (c) => {
        this.edited.set(c);
        this.confirmRemove.set(null);
      },
      error: (err) => this.formError.set(apiMessage(err)),
    });
  }

  protected levels(n: number): number[] {
    return Array.from({ length: n }, (_, i) => i + 1);
  }

  protected openDirector(): void {
    this.choosingDirector.set(true);
    this.directorError.set(null);
    this.directorSaved.set(null);
    this.api.directorCandidates(this.id()).subscribe({
      next: (list) => this.directorCandidates.set(list),
      error: (err) => this.directorError.set(apiMessage(err)),
    });
  }

  protected assignDirector(): void {
    if (!this.selectedDirectorCandidate) {
      this.directorError.set(translate('rect.fd.pickProfessor'));
      return;
    }
    this.directorSaving.set(true);
    this.api.assignDirector(this.id(), this.selectedDirectorCandidate).subscribe({
      next: ({ director }) => {
        this.directorSaving.set(false);
        this.choosingDirector.set(false);
        this.directorSaved.set(translate('rect.pd.headNow', { name: director.name }));
        this.selectedDirectorCandidate = '';
        this.data.reload();
      },
      error: (err) => {
        this.directorSaving.set(false);
        this.directorError.set(apiMessage(err));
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
}
