import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { ActivityView, MeetingRow } from '../../core/api/academic.models';
import { apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ContactService } from '../../core/workspace/contact';
import { formatBytes, formatDate, formatDateTime, formatDue, formatGrade, formatPct } from '../../shared/format/format';
import { Disclosure } from '../../shared/ui/disclosure/disclosure';
import { dayShort } from './weekday';

type Tab = 'curso' | 'notas' | 'asistencia' | 'reuniones';
// Message keys, translated in the template.
const KIND: Record<string, string> = { tarea: 'est.kind.tarea', proyecto: 'est.kind.proyecto', material: 'est.kind.material' };
const ATT: Record<string, string> = { presente: 'est.att.presente', tarde: 'est.att.tarde', justificada: 'est.att.justificada', ausente: 'est.att.ausente' };
const MODE: Record<string, string> = { integrada: 'est.mode.integrada', enlace: 'est.mode.enlace', presencial: 'est.mode.presencial' };
const EARLY_JOIN_MS = 10 * 60 * 1000;
const WEEK_MS = 7 * 24 * 3600 * 1000;

const startOf = (m: MeetingRow) => new Date(m.startsAt).getTime();
const endOf = (m: MeetingRow) => startOf(m) + m.durationMinutes * 60 * 1000;

/** One enrolled subject: the course (general space and cortes), published grades, attendance and meetings. */
@Component({
  selector: 'app-course-space',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, NgTemplateOutlet, Disclosure, TranslatePipe],
  templateUrl: './course-space.html',
  styleUrl: './course-space.scss',
})
export class CourseSpace {
  private readonly api = inject(AcademicApi);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  protected readonly contact = inject(ContactService);
  readonly id = input.required<string>();

  protected readonly data = rxResource({ params: () => this.id(), stream: ({ params }) => this.api.course(params) });
  protected readonly tab = signal<Tab>('curso');

  // The banner only needs minute-level freshness.
  protected readonly now = signal(Date.now());
  constructor() {
    const tick = setInterval(() => this.now.set(Date.now()), 30_000);
    inject(DestroyRef).onDestroy(() => clearInterval(tick));
  }

  private readonly activities = computed(() => this.data.value()?.activities ?? []);
  /** Anything without a corte lives in General: the professor's presentation, CV and course material. */
  protected readonly general = computed(() => this.activities().filter((a) => a.cut === null));
  protected readonly cuts = computed(() =>
    [1, 2, 3].map((n) => {
      const items = this.activities().filter((a) => a.cut === n);
      const upcoming = items.filter((a) => this.needsHandIn(a) && !this.overdue(a)).length;
      const overdue = items.filter((a) => this.needsHandIn(a) && this.overdue(a)).length;
      const parts = [
        translate('est.cs.activityCount', { count: items.length }),
        upcoming ? translate('est.cs.toSubmitCount', { count: upcoming }) : '',
        overdue ? translate('est.cs.overdueCount', { count: overdue }) : '',
      ].filter(Boolean);
      return { n, label: translate('est.cs.cut', { n }), items, meta: items.length ? parts.join(' · ') : translate('est.cs.noActivities') };
    }),
  );
  /** Still to hand in on time, as the dashboard counts it; missed deadlines are reported apart. */
  protected readonly toHandIn = computed(() => this.activities().filter((a) => this.needsHandIn(a) && !this.overdue(a)));
  protected readonly overdueCount = computed(() => this.activities().filter((a) => this.needsHandIn(a) && this.overdue(a)).length);
  protected readonly nextDue = computed(() => this.toHandIn().map((a) => a.dueAt).filter((d): d is string => !!d).sort()[0] ?? null);

  /** Cortes open on arrival: the one with the nearest deadline, any with a missed hand-in, and the one a link points at. */
  private readonly defaultOpen = computed(() => {
    // Read the clock without tracking it: the minute tick must not reopen cortes under the reader.
    const clock = Date.now();
    const open = new Set<number>();
    const all = this.activities();
    const upcoming = all
      .filter((a) => a.cut !== null && a.dueAt && new Date(a.dueAt).getTime() >= clock)
      .sort((x, y) => x.dueAt!.localeCompare(y.dueAt!))[0];
    const withActivities = this.cuts().filter((c) => c.items.length);
    open.add(upcoming?.cut ?? withActivities.at(-1)?.n ?? 1);
    for (const a of all) if (a.cut !== null && this.needsHandIn(a) && a.dueAt && new Date(a.dueAt).getTime() < clock) open.add(a.cut);
    const linked = all.find((a) => a.id === this.openActivity);
    if (linked?.cut) open.add(linked.cut);
    return open;
  });
  private readonly overrides = signal<Record<number, boolean>>({});
  protected readonly generalOpen = signal(true);
  protected isOpen(cut: number): boolean {
    return this.overrides()[cut] ?? this.defaultOpen().has(cut);
  }
  protected setOpen(cut: number, open: boolean): void {
    this.overrides.update((o) => ({ ...o, [cut]: open }));
  }

  protected readonly liveMeeting = computed(() =>
    (this.data.value()?.meetings ?? []).find((m) => m.status !== 'cancelada' && this.now() >= startOf(m) - EARLY_JOIN_MS && this.now() <= endOf(m)),
  );
  protected readonly nextMeeting = computed(() =>
    (this.data.value()?.meetings ?? [])
      .filter((m) => m.status !== 'cancelada' && startOf(m) - EARLY_JOIN_MS > this.now() && startOf(m) - this.now() < WEEK_MS)
      .sort((a, b) => startOf(a) - startOf(b))[0],
  );
  protected readonly upcomingMeetings = computed(() =>
    (this.data.value()?.meetings ?? []).filter((m) => m.status !== 'cancelada' && endOf(m) > this.now()).sort((a, b) => startOf(a) - startOf(b)),
  );
  protected readonly earlierMeetings = computed(() =>
    (this.data.value()?.meetings ?? []).filter((m) => m.status === 'cancelada' || endOf(m) <= this.now()),
  );

  /** Set when coming back from an activity page, so its corte opens. */
  private readonly openActivity = this.route.snapshot.queryParamMap.get('actividad');
  protected readonly error = signal<string | null>(null);

  protected readonly kind = KIND;
  protected readonly att = ATT;
  protected readonly mode = MODE;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly due = formatDue;
  protected readonly when = formatDateTime;
  protected readonly date = formatDate;
  protected readonly size = formatBytes;
  protected readonly day = dayShort;

  protected fileUrl(id: string): string {
    return this.api.fileUrl(id);
  }

  private needsHandIn(a: ActivityView): boolean {
    return a.kind !== 'material' && !a.mySubmission;
  }

  private overdue(a: ActivityView): boolean {
    return !!a.dueAt && new Date(a.dueAt).getTime() < this.now();
  }

  protected openChannel(): void {
    this.api.sectionConversation(this.id()).subscribe({
      next: (c) => this.router.navigate(['/estudiante/mensajes'], { queryParams: { c: c.id } }),
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected ended(m: MeetingRow): boolean {
    return endOf(m) <= this.now();
  }

  protected past(iso: string | null): boolean {
    return !!iso && new Date(iso).getTime() < this.now();
  }
}
