import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { AcademicApi } from '../../core/api/academic-api.service';
import { MeetingDraft, OfferSection } from '../../core/api/academic.models';
import { AuthService, apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { WeekBlock, WeekGrid } from '../../shared/ui/week-grid/week-grid';
import { localIsoDate } from '../../shared/format/format';

const WEEKDAYS = [
  { value: 1, label: 'rect.wdl.1' },
  { value: 2, label: 'rect.wdl.2' },
  { value: 3, label: 'rect.wdl.3' },
  { value: 4, label: 'rect.wdl.4' },
  { value: 5, label: 'rect.wdl.5' },
  { value: 6, label: 'rect.wdl.6' },
];
const STATUS: Record<string, string> = { borrador: 'rect.pd.st.borrador', publicado: 'rect.pd.st.publicado', cerrado: 'rect.pd.st.cerrado' };
const MODALITY: Record<string, string> = { presencial: 'rect.modality.presencial', virtual: 'rect.modality.virtual', hibrida: 'rect.modality.hibrida' };

interface Draft {
  id: string | null;
  subjectId: string;
  capacity: number;
  professorId: string;
  modality: string;
  meetings: MeetingDraft[];
}

function emptyDraft(subjectId = ''): Draft {
  return { id: null, subjectId, capacity: 40, professorId: '', modality: 'presencial', meetings: [{ weekday: 1, startsAt: '07:00', endsAt: '09:00', room: '' }] };
}

/**
 * The program's offer for a period: which pénsum subjects open groups, with
 * which professor, capacity and weekly slots. The server rejects professor and
 * room clashes; the cohort view shows how a semester's groups fit together.
 */
@Component({
  selector: 'app-offer-builder',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, WeekGrid, TranslatePipe],
  templateUrl: './offer-builder.html',
  styleUrl: './offer-builder.scss',
})
export class OfferBuilder {
  private readonly api = inject(AcademicApi);
  private readonly auth = inject(AuthService);

  protected readonly programId = computed(() => this.auth.me()?.roles.find((r) => r.role === 'director' && r.program)?.program?.id ?? null);
  protected readonly periods = rxResource({ stream: () => this.api.periods() });
  protected readonly editablePeriods = computed(() => {
    const today = localIsoDate();
    return (this.periods.value() ?? []).filter((p) => p.endsOn >= today);
  });
  protected readonly periodCode = signal<string | null>(null);
  protected readonly activePeriod = computed(
    () => this.periodCode() ?? this.editablePeriods().find((p) => p.enrollmentOpen)?.code ?? this.editablePeriods().find((p) => p.isCurrent)?.code ?? null,
  );

  protected readonly offer = rxResource({
    params: () => (this.programId() && this.activePeriod() ? { program: this.programId()!, period: this.activePeriod()! } : undefined),
    stream: ({ params }) => this.api.offer(params.program, params.period),
  });

  protected readonly level = signal<number | null>(null);
  protected readonly levels = computed(() => [...new Set((this.offer.value()?.pensum ?? []).map((s) => s.level))].sort((a, b) => a - b));
  protected readonly activeLevel = computed(() => this.level() ?? this.levels()[0] ?? null);
  protected readonly levelSubjects = computed(() => (this.offer.value()?.pensum ?? []).filter((s) => s.level === this.activeLevel()));
  protected readonly levelSections = computed(() => {
    const ids = new Set(this.levelSubjects().map((s) => s.subjectId));
    return (this.offer.value()?.sections ?? []).filter((s) => ids.has(s.subject.id));
  });
  protected readonly groupsBySubject = computed(() => {
    const map = new Map<string, OfferSection[]>();
    for (const s of this.offer.value()?.sections ?? []) map.set(s.subject.id, [...(map.get(s.subject.id) ?? []), s]);
    return map;
  });
  protected readonly view = signal<'lista' | 'horario'>('lista');
  protected readonly cohortGroup = signal('A');
  protected readonly cohortBlocks = computed<WeekBlock[]>(() =>
    this.levelSections()
      .filter((s) => s.groupCode === this.cohortGroup())
      .flatMap((s) =>
        s.meetings.map((m, i) => ({
          id: `${s.id}-${i}`, weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt,
          title: s.subject.name, detail: [s.professor?.name, m.room].filter(Boolean).join(' · '),
          tone: s.status === 'borrador' ? ('preview' as const) : ('default' as const),
        })),
      ),
  );
  protected readonly groupLetters = computed(() => [...new Set(this.levelSections().map((s) => s.groupCode))].sort());

  protected readonly draft = signal<Draft | null>(null);
  protected readonly saving = signal(false);
  protected readonly problems = signal<string[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly confirmDelete = signal<string | null>(null);

  protected readonly weekdays = WEEKDAYS;
  protected readonly status = STATUS;
  protected readonly modality = MODALITY;

  protected selectPeriod(code: string): void {
    this.periodCode.set(code);
    this.draft.set(null);
  }

  protected newGroup(subjectId = ''): void {
    this.problems.set([]);
    this.error.set(null);
    this.draft.set(emptyDraft(subjectId || this.levelSubjects()[0]?.subjectId || ''));
  }

  protected edit(s: OfferSection): void {
    this.problems.set([]);
    this.error.set(null);
    this.draft.set({
      id: s.id,
      subjectId: s.subject.id,
      capacity: s.capacity,
      professorId: s.professor?.id ?? '',
      modality: s.modality,
      meetings: s.meetings.map((m) => ({ weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt, room: m.room ?? '' })),
    });
  }

  protected patchDraft(patch: Partial<Draft>): void {
    this.draft.update((d) => (d ? { ...d, ...patch } : d));
  }

  protected patchMeeting(i: number, patch: Partial<MeetingDraft>): void {
    this.draft.update((d) => (d ? { ...d, meetings: d.meetings.map((m, j) => (j === i ? { ...m, ...patch } : m)) } : d));
  }

  protected addMeeting(): void {
    this.draft.update((d) => (d ? { ...d, meetings: [...d.meetings, { weekday: 3, startsAt: '07:00', endsAt: '09:00', room: '' }] } : d));
  }

  protected removeMeeting(i: number): void {
    this.draft.update((d) => (d ? { ...d, meetings: d.meetings.filter((_, j) => j !== i) } : d));
  }

  protected save(): void {
    const d = this.draft();
    const period = this.activePeriod();
    const program = this.programId();
    if (!d || !period || !program) return;
    if (!d.subjectId) {
      this.error.set(translate('rect.of.pickSubject'));
      return;
    }
    const meetings = d.meetings.map((m) => ({ ...m, weekday: Number(m.weekday), room: (m.room || '').trim() || null }));
    this.saving.set(true);
    this.problems.set([]);
    this.error.set(null);
    const request = d.id
      ? this.api.updateSection(d.id, { capacity: Number(d.capacity), professorId: d.professorId || null, modality: d.modality, meetings })
      : this.api.createSection({
          programId: program, period, subjectId: d.subjectId, capacity: Number(d.capacity),
          professorId: d.professorId || null, modality: d.modality, meetings,
        });
    request.subscribe({
      next: (s) => {
        this.saving.set(false);
        this.draft.set(null);
        this.notice.set(translate(d.id ? 'rect.of.updated' : 'rect.of.created', { code: s.groupCode, subject: s.subject.name }));
        this.offer.reload();
      },
      error: (err) => {
        this.saving.set(false);
        const conflicts = err?.error?.error?.details?.conflicts as string[] | undefined;
        if (conflicts?.length) this.problems.set(conflicts);
        else this.error.set(apiMessage(err));
      },
    });
  }

  protected publish(s: OfferSection): void {
    this.error.set(null);
    this.api.publishSection(s.id).subscribe({
      next: () => {
        this.notice.set(translate('rect.of.published', { code: s.groupCode, subject: s.subject.name }));
        this.offer.reload();
      },
      error: (err) => {
        const conflicts = err?.error?.error?.details?.conflicts as string[] | undefined;
        if (conflicts?.length) this.problems.set(conflicts);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected remove(s: OfferSection): void {
    this.api.deleteSection(s.id).subscribe({
      next: () => {
        this.confirmDelete.set(null);
        this.offer.reload();
      },
      error: (err) => {
        this.confirmDelete.set(null);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected subjectName(id: string): string {
    return this.offer.value()?.pensum.find((s) => s.subjectId === id)?.name ?? '';
  }
}
