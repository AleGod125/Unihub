import { EvolutionPoint } from '../../core/api/rector.models';
import { ChartSeries } from '../../shared/ui/line-chart/line-chart';
import { translate } from '../../core/i18n/i18n';
import { formatGrade, formatInt, formatPct } from '../../shared/format/format';

/** The three evolution charts shown for the university, a faculty or a program. */
export function evolutionCharts(points: EvolutionPoint[]): {
  title: string;
  labels: string[];
  series: ChartSeries[];
  format: (n: number) => string;
  fromZero: boolean;
  minSpan: number;
}[] {
  const labels = points.map((p) => p.period);
  return [
    {
      title: translate('rect.ov.kpi.enrolled'),
      labels,
      series: [{ name: translate('nav.students'), color: 'var(--series-1)', values: points.map((p) => p.students) }],
      format: (n) => formatInt(n),
      fromZero: true,
      minSpan: 0,
    },
    {
      title: translate('rect.chart.avgGrade'),
      labels,
      series: [{ name: translate('rect.col.average'), color: 'var(--series-1)', values: points.map((p) => p.averageGrade) }],
      format: (n) => formatGrade(n),
      fromZero: false,
      minSpan: 0.5,
    },
    {
      title: translate('rect.chart.dropoutByTerm'),
      labels,
      series: [{ name: translate('rect.kpi.dropout'), color: 'var(--series-1)', values: points.map((p) => p.desertionRate) }],
      format: (n) => formatPct(n),
      fromZero: true,
      minSpan: 0,
    },
  ];
}
