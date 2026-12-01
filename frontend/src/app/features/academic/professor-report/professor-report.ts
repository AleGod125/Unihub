import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatDate, formatGrade, formatInt } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { Stars } from '../../../shared/ui/stars';
import { WeekBlock, WeekGrid, weekdayName } from '../../../shared/ui/week-grid/week-grid';

/** One professor: groups and timetable this period, and the evolution of their rating. */
@Component({
  selector: 'app-professor-report',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, WeekGrid, Stars, ContactActions, TranslatePipe],
  templateUrl: './professor-report.html',
})
export class ProfessorReportPage {
  private readonly api = inject(AcademicApi);
  private readonly periods = inject(PeriodService);
  protected readonly contact = inject(ContactService);
  protected readonly base = injectWorkspaceBase();
  readonly id = input.required<string>();

  protected readonly data = rxResource({
    params: () => (this.periods.selected() ? { id: this.id(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.professorReport(params.id, params.period),
  });

  protected readonly blocks = computed<WeekBlock[]>(() =>
    (this.data.value()?.sections ?? []).flatMap((s) =>
      s.meetings.map((m, i) => ({
        id: `${s.id}-${i}`, weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt,
        title: s.subject, detail: [translate('acad.group', { code: s.groupCode }), m.room].filter(Boolean).join(' · '),
      })),
    ),
  );
  protected readonly maxCount = computed(() => Math.max(1, ...(this.data.value()?.ratings?.byPeriod ?? []).map((p) => p.count)));
  protected readonly grade = formatGrade;
  protected readonly int = formatInt;
  protected readonly date = formatDate;
  protected readonly weekday = (n: number) => weekdayName(n, 'short');
}
