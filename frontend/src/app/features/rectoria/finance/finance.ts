import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { rxResource, toObservable, toSignal } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { debounceTime } from 'rxjs';
import { RectorApi } from '../../../core/api/rector-api.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatCop, formatCopMillions, formatDate, formatInt, formatPct } from '../../../shared/format/format';
import { KpiCard } from '../../../shared/ui/kpi-card/kpi-card';
import { ChartSeries, LineChart } from '../../../shared/ui/line-chart/line-chart';

const PER_PAGE = 25;

// Billing reaches each role through its own scope: the API narrows the data, this only words the page.
const SCOPE_NOTE: Record<string, string> = {
  '/rectoria': 'rect.fin.scope.rectoria',
  '/decanato': 'rect.fin.scope.decanato',
  '/direccion': 'rect.fin.scope.direccion',
};

@Component({
  selector: 'app-finance',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [KpiCard, LineChart, RouterLink, TranslatePipe],
  templateUrl: './finance.html',
})
export class Finance {
  private readonly api = inject(RectorApi);
  protected readonly periods = inject(PeriodService);
  protected readonly base = injectWorkspaceBase();
  protected readonly scopeNote = SCOPE_NOTE[this.base] ?? SCOPE_NOTE['/rectoria'];

  protected readonly data = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.finance(params),
  });

  protected readonly chargeStatus = signal('');
  protected readonly chargeProgramId = signal('');
  protected readonly query = signal('');
  protected readonly page = signal(1);
  private readonly debouncedQuery = toSignal(toObservable(this.query).pipe(debounceTime(250)), { initialValue: '' });

  protected readonly charges = rxResource({
    params: () =>
      this.periods.selected()
        ? { period: this.periods.selected()!, programId: this.chargeProgramId(), status: this.chargeStatus(), q: this.debouncedQuery(), page: this.page(), perPage: PER_PAGE }
        : undefined,
    stream: ({ params }) => this.api.charges(params),
  });
  protected readonly chargePages = computed(() => Math.max(1, Math.ceil((this.charges.value()?.total ?? 0) / PER_PAGE)));
  protected readonly chargeStatusLabel: Record<string, string> = { pendiente: 'rect.fin.st.pendiente', parcial: 'rect.fin.st.parcial', pagado: 'rect.fin.st.pagado' };

  protected setChargeFilter(signalRef: { set: (v: string) => void }, value: string): void {
    signalRef.set(value);
    this.page.set(1);
  }

  protected readonly chart = computed(() => {
    const evolution = this.data.value()?.evolution ?? [];
    return {
      labels: evolution.map((e) => e.period),
      series: [
        { name: translate('rect.fin.billed'), color: 'var(--series-1)', values: evolution.map((e) => e.billed) },
        { name: translate('rect.fin.collected'), color: 'var(--series-2)', values: evolution.map((e) => e.collected) },
      ] satisfies ChartSeries[],
    };
  });
  protected readonly maxBilled = computed(() => Math.max(1, ...(this.data.value()?.byFaculty ?? []).map((f) => f.billed)));

  protected readonly cop = formatCop;
  protected readonly copM = formatCopMillions;
  protected readonly int = formatInt;
  protected readonly pct = formatPct;
  protected readonly date = formatDate;
}
