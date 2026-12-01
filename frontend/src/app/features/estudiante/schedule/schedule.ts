import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { WeekBlock, WeekGrid } from '../../../shared/ui/week-grid/week-grid';
import { dayShort } from '../weekday';

/** The student's weekly timetable: the current term, and the next one once they have enrolled in it. */
@Component({
  selector: 'app-schedule',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, WeekGrid, TranslatePipe],
  templateUrl: './schedule.html',
  styleUrl: './schedule.scss',
})
export class Schedule {
  private readonly api = inject(AcademicApi);
  private readonly picked = signal<string | undefined>(undefined);
  protected readonly data = rxResource({ params: () => ({ id: this.picked() }), stream: ({ params }) => this.api.studentSchedule(params.id) });
  protected readonly day = dayShort;

  protected readonly selected = computed(() => this.data.value()?.periods.find((p) => p.id === this.data.value()?.selectedId) ?? null);
  /** A term whose enrollment is open and which this student has not confirmed yet. */
  protected readonly toEnroll = computed(() => this.data.value()?.periods.find((p) => p.enrollmentOpen && !p.enrolled) ?? null);
  protected readonly blocks = computed<WeekBlock[]>(() =>
    (this.data.value()?.timetable ?? []).map((t, i) => ({
      id: `${t.sectionId}-${i}`, weekday: t.weekday, startsAt: t.startsAt, endsAt: t.endsAt, title: t.subject,
      detail: [t.room, translate('est.group', { code: t.groupCode })].filter(Boolean).join(' · '), link: ['/estudiante/asignaturas', t.sectionId],
    })),
  );

  protected pick(id: string): void {
    this.picked.set(id);
  }
}
