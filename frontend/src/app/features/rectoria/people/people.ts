import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { map } from 'rxjs';
import { RectorApi } from '../../../core/api/rector-api.service';
import { DeanCandidate, ProfessorPerformance } from '../../../core/api/rector.models';
import { AuthService, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { ContactService } from '../../../core/workspace/contact';
import { Delta } from '../../../shared/ui/delta/delta';

const DOCUMENT_TYPES = ['CC', 'TI', 'CE', 'PA'];
const EMPLOYMENTS = [
  { id: 'planta', label: 'rect.pe.employment.planta' },
  { id: 'catedra', label: 'rect.pe.employment.catedra' },
];
const ACADEMIC_DEGREES = [
  { id: 'pregrado', label: 'rect.degree.pregrado' },
  { id: 'especializacion', label: 'rect.degree.especializacion' },
  { id: 'maestria', label: 'rect.degree.maestria' },
  { id: 'doctorado', label: 'rect.degree.doctorado' },
];

type Tab = 'decanos' | 'directores' | 'profesores';
type Post = 'decano' | 'director';
type HireRole = 'profesor' | Post;
type SortKey = 'averageGrade' | 'approvalRate' | 'attendanceRate' | 'students';

const DEGREE: Record<string, string> = {
  doctorado: 'rect.degree.doctorado',
  maestria: 'rect.degree.maestria',
  especializacion: 'rect.degree.especializacion',
  pregrado: 'rect.degree.pregrado',
};

@Component({
  selector: 'app-people',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, Delta, ContactActions, FormsModule, TranslatePipe],
  templateUrl: './people.html',
})
export class People {
  private readonly api = inject(RectorApi);
  private readonly periods = inject(PeriodService);
  private readonly router = inject(Router);
  protected readonly contact = inject(ContactService);
  protected readonly auth = inject(AuthService);
  protected readonly base = '/rectoria';
  protected readonly canManagePeople = computed(() => this.auth.can('people.manage'));
  /** ?tab= query parameter (bound by the router). */
  readonly tab = input<Tab | undefined>();
  protected readonly current = computed<Tab>(() => this.tab() ?? 'decanos');

  protected readonly tabs: { id: Tab; label: string }[] = [
    { id: 'decanos', label: 'rect.pe.tab.decanos' },
    { id: 'directores', label: 'rect.pe.tab.directores' },
    { id: 'profesores', label: 'rect.pe.tab.profesores' },
  ];

  protected readonly deans = rxResource({
    params: () => (this.current() === 'decanos' ? (this.periods.selected() ?? undefined) : undefined),
    stream: ({ params }) => this.api.deans(params),
  });
  protected readonly directors = rxResource({
    params: () => (this.current() === 'directores' ? (this.periods.selected() ?? undefined) : undefined),
    stream: ({ params }) => this.api.directors(params),
  });
  protected readonly professors = rxResource({
    params: () => (this.current() === 'profesores' ? (this.periods.selected() ?? undefined) : undefined),
    stream: ({ params }) => this.api.professors(params),
  });

  protected readonly query = signal('');
  protected readonly sortKey = signal<SortKey>('averageGrade');
  protected readonly sortedProfessors = computed(() => {
    const q = this.query().trim().toLowerCase();
    const key = this.sortKey();
    const rows: ProfessorPerformance[] = (this.professors.value() ?? []).filter(
      (p) => !q || `${p.name} ${p.email} ${p.faculty}`.toLowerCase().includes(q),
    );
    return [...rows].sort((a, b) => (b[key] ?? -1) - (a[key] ?? -1));
  });

  protected readonly withGroups = computed(() => (this.professors.value() ?? []).filter((p) => p.sections > 0).length);

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly degree = (d: string) => (DEGREE[d] ? translate(DEGREE[d]) : d);

  protected select(tab: Tab): void {
    this.router.navigate([], { queryParams: { tab }, replaceUrl: true });
  }

  // Units the posts attach to: needed for vacancies and for the hire / appoint forms.
  protected readonly hiring = signal(false);
  protected readonly appoint = signal<{ professorId: string | null; professorName: string | null } | null>(null);
  private readonly formsOpen = computed(() => this.hiring() || this.appoint() !== null);
  protected readonly faculties = rxResource({
    params: () => (this.formsOpen() || this.current() === 'decanos' ? (this.periods.selected() ?? undefined) : undefined),
    stream: ({ params }) => this.api.faculties(params),
  });
  protected readonly programs = rxResource({
    params: () => (this.formsOpen() || this.current() === 'directores' ? (this.periods.selected() ?? undefined) : undefined),
    stream: ({ params }) => this.api.programs(params),
  });
  protected readonly vacantFaculties = computed(() => (this.faculties.value() ?? []).filter((f) => f.isActive && !f.dean));
  protected readonly vacantPrograms = computed(() => (this.programs.value() ?? []).filter((p) => p.isActive && !p.director));

  /** Who holds the post today, so the form can say who is being replaced. */
  protected holderOf(post: Post, unitId: string): string | null {
    if (!unitId) return null;
    return post === 'decano'
      ? (this.faculties.value()?.find((f) => f.id === unitId)?.dean?.name ?? null)
      : (this.programs.value()?.find((p) => p.id === unitId)?.director?.name ?? null);
  }

  private reloadAll(): void {
    this.deans.reload();
    this.directors.reload();
    this.professors.reload();
    this.faculties.reload();
    this.programs.reload();
  }

  // Fire (decano, director or profesor)
  protected readonly confirmFireUserId = signal<string | null>(null);
  protected readonly firing = signal(false);
  protected readonly fireError = signal<string | null>(null);
  protected readonly fired = signal<string | null>(null);

  protected fire(userId: string, name: string): void {
    this.firing.set(true);
    this.fireError.set(null);
    this.api.deactivatePerson(userId).subscribe({
      next: () => {
        this.firing.set(false);
        this.confirmFireUserId.set(null);
        this.fired.set(translate('rect.fd.fired', { name }));
        this.reloadAll();
      },
      error: (err) => {
        this.firing.set(false);
        this.fireError.set(apiMessage(err));
      },
    });
  }

  // Hire someone new, as a professor or straight into a decano / director post
  protected readonly documentTypes = DOCUMENT_TYPES;
  protected readonly employments = EMPLOYMENTS;
  protected readonly academicDegrees = ACADEMIC_DEGREES;
  protected hireRole: HireRole = 'profesor';
  protected newGivenNames = '';
  protected newFirstSurname = '';
  protected newSecondSurname = '';
  protected newDocumentType = 'CC';
  protected newDocumentNumber = '';
  protected newFacultyId = '';
  protected newProgramId = '';
  protected newEmployment = 'planta';
  protected newAcademicDegree = 'pregrado';
  protected newContactEmail = '';
  protected readonly hireSaving = signal(false);
  protected readonly hireError = signal<string | null>(null);
  protected readonly hired = signal<{ name: string; email: string; activationCode: string; post: string | null; mail: string } | null>(null);

  protected openHire(role: HireRole = 'profesor', unitId = ''): void {
    this.appoint.set(null);
    this.hireRole = role;
    this.newFacultyId = role === 'director' ? '' : unitId;
    this.newProgramId = role === 'director' ? unitId : '';
    this.hireError.set(null);
    this.hired.set(null);
    this.hiring.set(true);
  }

  protected hireProfessor(): void {
    const director = this.hireRole === 'director';
    if (this.newGivenNames.trim().length < 2 || this.newFirstSurname.trim().length < 2) {
      this.hireError.set(translate('rect.pe.needName'));
      return;
    }
    if (this.newDocumentNumber.trim().length < 5) {
      this.hireError.set(translate('rect.pe.needDocument'));
      return;
    }
    if (director ? !this.newProgramId : !this.newFacultyId) {
      this.hireError.set(translate(director ? 'rect.pe.needProgram' : 'rect.pe.needFaculty'));
      return;
    }
    this.hireSaving.set(true);
    this.hireError.set(null);
    this.api
      .hireProfessor({
        givenNames: this.newGivenNames.trim(),
        firstSurname: this.newFirstSurname.trim(),
        secondSurname: this.newSecondSurname.trim() || undefined,
        documentType: this.newDocumentType,
        documentNumber: this.newDocumentNumber.trim(),
        role: this.hireRole,
        facultyId: director ? undefined : this.newFacultyId,
        programId: director ? this.newProgramId : undefined,
        employment: this.newEmployment,
        academicDegree: this.newAcademicDegree,
        contactEmail: this.newContactEmail.trim() || undefined,
      })
      .subscribe({
        next: ({ professor, activationCode, appointment, email }) => {
          this.hireSaving.set(false);
          this.hiring.set(false);
          this.hired.set({
            name: professor.name,
            email: professor.email ?? '',
            activationCode,
            mail: translate('rect.pe.mail.' + email.status, { to: email.to ?? '' }),
            post: appointment ? translate('rect.pe.postOf', { role: translate('rect.post.' + appointment.role), unit: appointment.unit }) : null,
          });
          this.newGivenNames = '';
          this.newFirstSurname = '';
          this.newSecondSurname = '';
          this.newDocumentNumber = '';
          this.newContactEmail = '';
          this.reloadAll();
        },
        error: (err) => {
          this.hireSaving.set(false);
          this.hireError.set(apiMessage(err));
        },
      });
  }

  // Name someone who already works here (a professor, or a vacancy's candidate) as decano or director
  protected appointPost: Post = 'director';
  protected appointUnitId = '';
  protected appointProfessorId = '';
  protected readonly appointQuery = signal('');
  protected readonly appointCandidates = signal<DeanCandidate[]>([]);
  protected readonly filteredAppointCandidates = computed(() => {
    const q = this.appointQuery().trim().toLowerCase();
    const list = this.appointCandidates();
    return (q ? list.filter((c) => `${c.name} ${c.email}`.toLowerCase().includes(q)) : list).slice(0, 40);
  });
  protected readonly appointSaving = signal(false);
  protected readonly appointError = signal<string | null>(null);
  protected readonly appointed = signal<string | null>(null);

  protected openAppoint(post: Post, unitId = '', professor: { id: string; name: string } | null = null): void {
    this.hiring.set(false);
    this.appoint.set({ professorId: professor?.id ?? null, professorName: professor?.name ?? null });
    this.appointPost = post;
    this.appointUnitId = unitId;
    this.appointProfessorId = '';
    this.appointQuery.set('');
    this.appointError.set(null);
    this.appointed.set(null);
    this.loadAppointCandidates();
  }

  protected changeAppointPost(): void {
    this.appointUnitId = '';
    this.loadAppointCandidates();
  }

  protected loadAppointCandidates(): void {
    this.appointProfessorId = '';
    this.appointCandidates.set([]);
    if (this.appoint()?.professorId || !this.appointUnitId) return;
    const candidates =
      this.appointPost === 'decano' ? this.api.deanCandidates(this.appointUnitId) : this.api.directorCandidates(this.appointUnitId);
    candidates.subscribe({
      next: (list) => this.appointCandidates.set(list),
      error: (err) => this.appointError.set(apiMessage(err)),
    });
  }

  protected appointNow(): void {
    const professorId = this.appoint()?.professorId ?? this.appointProfessorId;
    if (!this.appointUnitId) {
      this.appointError.set(translate(this.appointPost === 'decano' ? 'rect.pe.needFaculty' : 'rect.pe.needProgramShort'));
      return;
    }
    if (!professorId) {
      this.appointError.set(translate('rect.fd.pickProfessor'));
      return;
    }
    const unit =
      this.appointPost === 'decano'
        ? this.faculties.value()?.find((f) => f.id === this.appointUnitId)?.name
        : this.programs.value()?.find((p) => p.id === this.appointUnitId)?.name;
    const post = this.appointPost;
    const call =
      post === 'decano'
        ? this.api.assignDean(this.appointUnitId, professorId).pipe(map((r) => r.dean))
        : this.api.assignDirector(this.appointUnitId, professorId).pipe(map((r) => r.director));
    this.appointSaving.set(true);
    this.appointError.set(null);
    call.subscribe({
      next: (person) => {
        this.appointSaving.set(false);
        this.appoint.set(null);
        this.appointed.set(translate(post === 'decano' ? 'rect.pe.nowDean' : 'rect.pe.nowHead', { name: person.name, unit: unit ?? translate('rect.pe.theUnit') }));
        this.reloadAll();
      },
      error: (err) => {
        this.appointSaving.set(false);
        this.appointError.set(apiMessage(err));
      },
    });
  }
}
