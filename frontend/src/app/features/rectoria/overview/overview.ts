import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { RectorApi } from '../../../core/api/rector-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { Delta } from '../../../shared/ui/delta/delta';
import { KpiCard } from '../../../shared/ui/kpi-card/kpi-card';
import { LineChart } from '../../../shared/ui/line-chart/line-chart';
import { evolutionCharts } from '../shared';
import { Welcome } from '../welcome/welcome';

@Component({
  selector: 'app-overview',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [KpiCard, LineChart, Delta, RouterLink, Welcome, TranslatePipe],
  templateUrl: './overview.html',
})
export class Overview {
  private readonly api = inject(RectorApi);
  protected readonly periods = inject(PeriodService);

  protected readonly overview = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.overview(params),
  });
  protected readonly faculties = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.faculties(params),
  });

  protected readonly isEmptyInstitution = computed(
    () => !this.faculties.isLoading() && (this.faculties.value() ?? []).length === 0,
  );

  protected readonly charts = computed(() => evolutionCharts(this.overview.value()?.evolution ?? []));
  protected readonly maxStudents = computed(() =>
    Math.max(1, ...(this.faculties.value() ?? []).map((f) => f.metrics.students.value ?? 0)),
  );

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
