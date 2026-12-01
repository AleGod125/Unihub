import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { ContactService } from '../../../core/workspace/contact';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { ContactActions } from '../../../shared/ui/contact-actions/contact-actions';
import { AlertReasons } from '../alerts/alert-reasons';

/** What a program's direction looks at beyond the institutional indicators. */
@Component({
  selector: 'app-program-insights',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, AlertReasons, ContactActions, TranslatePipe],
  templateUrl: './program-insights.html',
})
export class ProgramInsightsPanel {
  private readonly api = inject(AcademicApi);
  private readonly periods = inject(PeriodService);
  protected readonly contact = inject(ContactService);
  protected readonly base = injectWorkspaceBase();
  readonly programId = input.required<string>();

  protected readonly data = rxResource({
    params: () => (this.periods.selected() ? { id: this.programId(), period: this.periods.selected()! } : undefined),
    stream: ({ params }) => this.api.programInsights(params.id, params.period),
  });
  protected readonly maxLevel = computed(() => Math.max(1, ...(this.data.value()?.distribution ?? []).map((d) => d.students)));
  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
