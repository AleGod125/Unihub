import { ChangeDetectionStrategy, Component, computed, inject, linkedSignal, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { GradeCard, GradeReport } from '../../../core/api/academic.models';
import { localeTag } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatGrade } from '../../../shared/format/format';

type Outcome = 'passed' | 'failed' | 'progress';

/** The report card: every subject with its published evaluations, the running or final grade and the averages. */
@Component({
  selector: 'app-grades',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './grades.html',
  styleUrl: './grades.scss',
})
export class Grades {
  private readonly api = inject(AcademicApi);
  protected readonly periodId = signal<string>('');
  protected readonly data = rxResource({ params: () => this.periodId(), stream: ({ params }) => this.api.grades(params || undefined) });
  // Keep the last report on screen while a filter change loads, so the filters are never torn down mid-use.
  private readonly view = linkedSignal<{ value: GradeReport | undefined; id: string }, { report: GradeReport; id: string } | null>({
    source: () => ({ value: this.data.value(), id: this.periodId() }),
    computation: (src, previous) => (src.value ? { report: src.value, id: src.id } : (previous?.value ?? null)),
  });
  protected readonly report = computed(() => this.view()?.report ?? null);
  /** Whether the report on screen is for one period (it may lag the select while loading). */
  protected readonly filtered = computed(() => !!this.view()?.id);
  protected readonly average = computed(() => {
    const d = this.report();
    return d ? (this.filtered() ? d.periodAverage : d.cumulativeAverage) : null;
  });
  protected readonly grade = formatGrade;

  /** The grade box is tinted by outcome, and always says it in words too. */
  protected outcome(card: GradeCard): Outcome {
    if (card.finalGrade === null) return 'progress';
    return (card.passed ?? card.finalGrade >= (this.report()?.passingGrade ?? 3)) ? 'passed' : 'failed';
  }

  protected weight(value: number): string {
    return `${new Intl.NumberFormat(localeTag(), { maximumFractionDigits: 2 }).format(value)}%`;
  }
}
