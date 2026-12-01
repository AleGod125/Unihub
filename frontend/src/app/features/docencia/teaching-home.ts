import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { AuthService } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatTime, formatGrade, formatLongDay, formatPct, localIsoDate } from '../../shared/format/format';
import { Stars } from '../../shared/ui/stars';
import { DueCalendar, DueItem } from '../../shared/ui/due-calendar/due-calendar';
import { WeekBlock, WeekGrid } from '../../shared/ui/week-grid/week-grid';

type ScheduleView = 'diario' | 'semanal';
type AgendaItem = { time: string; endTime: string | null; title: string; detail: string; link: unknown[]; queryParams: Record<string, string> | null };

/** The professor's day at a glance: what's pending, what's today, and where to go for the rest. */
@Component({
  selector: 'app-teaching-home',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, WeekGrid, DueCalendar, Stars, TranslatePipe],
  templateUrl: './teaching-home.html',
  styleUrl: './teaching-home.scss',
})
export class TeachingHome {
  private readonly api = inject(AcademicApi);
  private readonly auth = inject(AuthService);
  protected readonly data = rxResource({ stream: () => this.api.teachingDashboard() });
  protected readonly firstName = computed(() => this.auth.me()?.user.name.split(' ')[0] ?? '');

  protected readonly scheduleView = signal<ScheduleView>('diario');
  protected readonly today = localIsoDate();
  protected readonly todayLabel = computed(() => formatLongDay(this.today));
  // ISO weekday (1 = lunes … 7 = domingo), matching how the backend numbers it.
  private readonly todayWeekday = (() => {
    const js = new Date(`${this.today}T12:00:00`).getDay();
    return js === 0 ? 7 : js;
  })();

  protected readonly periodLine = computed(() => {
    const d = this.data.value();
    if (!d?.period) return '';
    return translate('doc.home.period', {
      code: d.period.code,
      groups: translate('doc.n.groups', { count: d.groups.length }),
      students: translate('doc.n.students', { count: this.totalStudents() }),
    });
  });

  protected readonly blocks = computed<WeekBlock[]>(() =>
    (this.data.value()?.timetable ?? []).map((t, i) => ({
      id: `${t.sectionId}-${i}`, weekday: t.weekday, startsAt: t.startsAt, endsAt: t.endsAt, title: t.subject,
      detail: [translate('doc.group', { code: t.groupCode }), t.room].filter(Boolean).join(' · '), link: ['/docencia/grupos', t.sectionId],
    })),
  );

  /** Today's slice of the same weekly timetable behind "Semanal", plus today's meetings — one
   * schedule, two formats. (Using the forward-looking "nextClasses" here would show an empty day
   * once today's last class had passed, while "Semanal" kept showing it: two views of "today"
   * disagreeing with each other.) */
  protected readonly todayAgenda = computed<AgendaItem[]>(() => {
    const d = this.data.value();
    if (!d) return [];
    const classes: AgendaItem[] = d.timetable
      .filter((t) => t.weekday === this.todayWeekday)
      .map((t) => ({
        time: t.startsAt, endTime: t.endsAt, title: t.subject,
        detail: [translate('doc.group', { code: t.groupCode }), t.room].filter(Boolean).join(' · '),
        link: ['/docencia/grupos', t.sectionId], queryParams: null,
      }));
    const meetings: AgendaItem[] = d.meetings
      .filter((m) => m.startsAt.slice(0, 10) === this.today)
      .map((m) => ({
        time: formatTime(m.startsAt), endTime: null, title: m.title,
        detail: m.mode === 'presencial' ? translate('doc.home.inPersonMeeting') : translate('doc.home.videoCall'),
        link: ['/docencia/grupos', m.sectionId], queryParams: { tab: 'reuniones' },
      }));
    return [...classes, ...meetings].sort((a, b) => a.time.localeCompare(b.time));
  });

  protected readonly totalStudents = computed(() => (this.data.value()?.groups ?? []).reduce((a, g) => a + g.students, 0));
  protected readonly pendingReview = computed(() => (this.data.value()?.toReview ?? []).reduce((a, r) => a + r.pending, 0));
  protected readonly upcomingDeadlines = computed(() => this.data.value()?.deadlines.length ?? 0);
  /** The first six activities waiting for grades, with the course each one belongs to. */
  protected readonly reviewQueue = computed(() => {
    const d = this.data.value();
    const groups = new Map((d?.groups ?? []).map((g) => [g.id, g]));
    return (d?.toReview ?? [])
      .filter((r) => r.pending > 0)
      .slice(0, 6)
      .map((r) => ({ ...r, course: groups.get(r.sectionId) }));
  });
  protected readonly dueItems = computed<DueItem[]>(() =>
    (this.data.value()?.deadlines ?? []).map((d) => ({ date: d.dueAt, label: d.title })),
  );

  protected readonly course = (c: { subject: string; groupCode: string } | undefined): string =>
    c ? `${c.subject} · ${translate('doc.group', { code: c.groupCode })}` : translate('doc.home.course');
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
