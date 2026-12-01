import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { StudentDashboard } from '../../core/api/academic.models';
import { AuthService } from '../../core/auth/auth.service';
import { LiveMeetingsService } from '../../core/live/live-meetings.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatDue, formatGrade, formatLongDay, formatPct, formatTime, localIsoDate } from '../../shared/format/format';
import { DueCalendar, DueItem } from '../../shared/ui/due-calendar/due-calendar';
import { WeekBlock, WeekGrid } from '../../shared/ui/week-grid/week-grid';
import { AlertReasons } from '../academic/alerts/alert-reasons';

type ScheduleView = 'diario' | 'semanal';
type Pending = StudentDashboard['pendingActivities'][number];
type AgendaItem = { time: string; endTime: string | null; title: string; detail: string; link: unknown[] | null; joinUrl: string | null };

const DAY = 86_400_000;

/** The student's day: what's due, what's today, then where to go for each course. */
@Component({
  selector: 'app-student-home',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, WeekGrid, DueCalendar, AlertReasons, TranslatePipe],
  templateUrl: './student-home.html',
  styleUrl: './student-home.scss',
})
export class StudentHome {
  private readonly api = inject(AcademicApi);
  private readonly auth = inject(AuthService);
  private readonly liveMeetings = inject(LiveMeetingsService);
  /** Classes my professors have open right now: the top of the work queue. */
  protected readonly liveNow = computed(() => this.liveMeetings.live().filter((m) => !m.isHost));
  protected readonly data = rxResource({ stream: () => this.api.studentDashboard() });
  protected readonly firstName = computed(() => this.auth.me()?.user.name.split(' ')[0] ?? '');

  protected readonly scheduleView = signal<ScheduleView>('diario');
  protected readonly today = localIsoDate();
  protected readonly todayLabel = computed(() => formatLongDay(this.today));
  // ISO weekday (1 = lunes … 7 = domingo), matching how the backend numbers it.
  private readonly todayWeekday = (() => {
    const js = new Date(`${this.today}T12:00:00`).getDay();
    return js === 0 ? 7 : js;
  })();

  protected readonly blocks = computed<WeekBlock[]>(() =>
    (this.data.value()?.timetable ?? []).map((t, i) => ({
      id: `${t.sectionId}-${i}`, weekday: t.weekday, startsAt: t.startsAt, endsAt: t.endsAt, title: t.subject,
      detail: [t.room, translate('est.group', { code: t.groupCode })].filter(Boolean).join(' · '), link: ['/estudiante/asignaturas', t.sectionId],
    })),
  );

  /** Today's slice of the same weekly timetable behind "Semanal", plus today's video calls: one schedule, two formats. */
  protected readonly todayAgenda = computed<AgendaItem[]>(() => {
    const d = this.data.value();
    if (!d) return [];
    const classes: AgendaItem[] = d.timetable
      .filter((t) => t.weekday === this.todayWeekday)
      .map((t) => ({
        time: t.startsAt, endTime: t.endsAt, title: t.subject,
        detail: [translate('est.group', { code: t.groupCode }), t.room].filter(Boolean).join(' · '),
        link: ['/estudiante/asignaturas', t.sectionId], joinUrl: null,
      }));
    const meetings: AgendaItem[] = d.upcomingMeetings
      .filter((m) => localIsoDate(new Date(m.startsAt)) === this.today)
      .map((m) => ({
        time: formatTime(m.startsAt), endTime: null, title: m.title, detail: `${m.subject} · ${translate('est.videoCall')}`,
        link: ['/estudiante/asignaturas', m.sectionId], joinUrl: m.joinUrl,
      }));
    return [...classes, ...meetings].sort((a, b) => a.time.localeCompare(b.time));
  });

  /** One sentence for the header: what is happening in class today. */
  protected readonly todayLine = computed(() => {
    const classes = (this.data.value()?.timetable ?? [])
      .filter((t) => t.weekday === this.todayWeekday)
      .sort((a, b) => a.startsAt.localeCompare(b.startsAt));
    if (!classes.length) return translate('est.home.noClasses');
    const hm = new Date().toTimeString().slice(0, 5);
    const next = classes.find((c) => c.endsAt > hm);
    if (!next) return translate('est.home.noMoreClasses');
    return next.startsAt <= hm
      ? translate('est.home.classNow', { subject: next.subject, time: next.endsAt })
      : translate('est.home.classToday', { subject: next.subject, time: next.startsAt });
  });

  private readonly sortedPending = computed<Pending[]>(() =>
    [...(this.data.value()?.pendingActivities ?? [])].sort((a, b) => a.dueAt.localeCompare(b.dueAt)),
  );
  protected readonly nextDue = computed(() => this.sortedPending()[0] ?? null);
  protected readonly dueItems = computed<DueItem[]>(() => this.sortedPending().map((a) => ({ date: a.dueAt, label: a.title })));

  /** The first six pending items, grouped by how soon they are due. */
  protected readonly dueGroups = computed(() => {
    const now = Date.now();
    const groups: { key: string; items: Pending[] }[] = [];
    for (const a of this.sortedPending().slice(0, 6)) {
      const at = new Date(a.dueAt).getTime();
      const key = at < now ? 'est.home.groupOverdue' : at <= now + 7 * DAY ? 'est.home.groupWeek' : 'est.home.groupLater';
      const last = groups[groups.length - 1];
      if (last?.key === key) last.items.push(a);
      else groups.push({ key, items: [a] });
    }
    return groups;
  });

  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly due = formatDue;

  protected urgent(iso: string): boolean {
    return new Date(iso).getTime() - Date.now() < 48 * 3_600_000;
  }
}
