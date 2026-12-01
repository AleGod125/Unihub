import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { PeriodService } from '../../../core/period/period.service';
import { injectWorkspaceBase } from '../../../core/workspace/workspace';
import { formatGrade, formatInt } from '../../../shared/format/format';
import { AlertReasons } from './alert-reasons';

/** Students who may need follow-up, within the caller's scope, with the reasons spelled out. */
@Component({
  selector: 'app-alerts',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, AlertReasons, TranslatePipe],
  templateUrl: './alerts.html',
})
export class Alerts {
  private readonly api = inject(AcademicApi);
  private readonly periods = inject(PeriodService);
  protected readonly base = injectWorkspaceBase();
  protected readonly data = rxResource({
    params: () => this.periods.selected() ?? undefined,
    stream: ({ params }) => this.api.alerts(params, { limit: 150 }),
  });
  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
}
