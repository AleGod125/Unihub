import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { ContactService } from '../../../core/workspace/contact';
import { formatDateTime, formatDue, formatGrade, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { dayShort } from '../weekday';

const WEEK_MS = 7 * 24 * 3600 * 1000;

/** Every course the student is taking this period, with what to hand in next and when the class meets. */
@Component({
  selector: 'app-my-courses',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, ContactActions, TranslatePipe],
  templateUrl: './my-courses.html',
  styleUrl: './my-courses.scss',
})
export class MyCourses {
  private readonly api = inject(AcademicApi);
  protected readonly contact = inject(ContactService);
  protected readonly data = rxResource({ stream: () => this.api.studentDashboard() });

  protected readonly rows = computed(() => {
    const d = this.data.value();
    if (!d) return [];
    return d.courses.map((course) => {
      const pending = d.pendingActivities.filter((a) => a.sectionId === course.sectionId);
      const next = pending.map((a) => a.dueAt).sort()[0] ?? null;
      const meeting = d.upcomingMeetings.find(
        (m) => m.sectionId === course.sectionId && new Date(m.startsAt).getTime() - Date.now() < WEEK_MS,
      );
      return {
        course,
        slots: d.timetable.filter((t) => t.sectionId === course.sectionId),
        pending: pending.length,
        next,
        meeting: meeting ?? null,
      };
    });
  });
  protected readonly credits = computed(() => (this.data.value()?.courses ?? []).reduce((sum, c) => sum + c.credits, 0));

  protected readonly day = dayShort;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
  protected readonly due = formatDue;
  protected readonly when = formatDateTime;
}
