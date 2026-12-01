import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { weekdayShort } from '../weekday';

/** Every course the professor teaches this period: where to go to run it. */
@Component({
  selector: 'app-groups-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './groups-list.html',
})
export class GroupsList {
  private readonly api = inject(AcademicApi);
  protected readonly data = rxResource({ stream: () => this.api.teachingDashboard() });
  /** Submissions waiting for a grade, per course. */
  protected readonly pending = computed(() => {
    const sums = new Map<string, number>();
    for (const r of this.data.value()?.toReview ?? []) sums.set(r.sectionId, (sums.get(r.sectionId) ?? 0) + r.pending);
    return sums;
  });
  protected readonly day = weekdayShort;
  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
