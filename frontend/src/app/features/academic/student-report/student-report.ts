import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatGrade, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { LineChart } from '../../../shared/ui/line-chart/line-chart';
import { WeekBlock, WeekGrid } from '../../../shared/ui/week-grid/week-grid';
import { AlertReasons } from '../alerts/alert-reasons';

/** One student, as the academic direction sees them: this period, timetable, history and warnings. */
@Component({
  selector: 'app-student-report',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, WeekGrid, LineChart, AlertReasons, ContactActions, TranslatePipe],
  templateUrl: './student-report.html',
})
export class StudentReportPage {
  private readonly api = inject(AcademicApi);
  private readonly periods = inject(PeriodService);
  protected readonly contact = inject(ContactService);
  protected readonly base = injectWorkspaceBase();
  readonly id = input.required<string>();

  protected readonly data = rxResource({
    params: () => (this.periods.selected() ? { id: this.id(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.studentReport(params.id, params.period),
  });

  protected readonly blocks = computed<WeekBlock[]>(() =>
    (this.data.value()?.timetable ?? []).map((t, i) => ({
      id: `${t.subject}-${i}`, weekday: t.weekday, startsAt: t.startsAt, endsAt: t.endsAt,
      title: t.subject, detail: [t.groupCode && translate('acad.group', { code: t.groupCode }), t.room].filter(Boolean).join(' · '),
    })),
  );

  protected readonly gpaSeries = computed(() => {
    const evo = this.data.value()?.evolution ?? [];
    return {
      labels: evo.map((e) => e.period),
      series: [{ name: translate('acad.termAverage'), color: 'var(--series-1)', values: evo.map((e) => e.gpa) }],
    };
  });

  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
