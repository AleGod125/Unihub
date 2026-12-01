import { ChangeDetectionStrategy, Component, computed, inject, input } from '@angular/core';
import { AuthService } from '../../../core/auth/auth.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { ProgramDetail } from '../../rectoria/program-detail/program-detail';
import { ProgramInsightsPanel } from './program-insights';

/** A program as its direction sees it: Rectoría's program indicators plus the direction's own panels. */
@Component({
  selector: 'app-program-view',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ProgramDetail, ProgramInsightsPanel, TranslatePipe],
  template: `
    @if (programId(); as pid) {
      <app-program-detail [id]="pid" />
      <div class="stack-gap"><app-program-insights [programId]="pid" /></div>
    } @else {
      <p class="error-state" role="alert">{{ 'acad.noProgram' | t }}</p>
    }
  `,
})
export class ProgramView {
  private readonly auth = inject(AuthService);
  /** From the URL (a dean drilling into a program) or from the director's own assignment. */
  readonly id = input<string | undefined>(undefined);
  protected readonly programId = computed(
    () => this.id() ?? this.auth.me()?.roles.find((r) => r.role === 'director' && r.program)?.program?.id ?? null,
  );
}
