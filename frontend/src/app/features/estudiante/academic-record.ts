import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../core/api/academic-api.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatGrade, formatPct } from '../../shared/format/format';

const PERIOD_STATUS = new Set(['activo', 'retirado', 'graduado', 'aplazado']);

/** The whole programme at a glance (the pénsum map) and every period studied so far. */
@Component({
  selector: 'app-academic-record',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './academic-record.html',
  styleUrl: './academic-record.scss',
})
export class AcademicRecord {
  private readonly api = inject(AcademicApi);
  protected readonly progress = rxResource({ stream: () => this.api.progress() });
  protected readonly history = rxResource({ stream: () => this.api.history() });
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;

  /** Subject status (aprobada, cursando…) as shown to the student. */
  protected status(value: string): string {
    return translate(`est.st.${value}`);
  }

  protected periodStatus(value: string): string {
    return PERIOD_STATUS.has(value) ? translate(`est.ps.${value}`) : value;
  }
}
