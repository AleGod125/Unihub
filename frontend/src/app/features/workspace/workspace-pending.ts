import { ChangeDetectionStrategy, Component, computed, inject } from '@angular/core';
import { ROLE_KEY } from '../../core/auth/auth.models';
import { AuthService } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

/** Signed-in roles whose workspace is not built yet (only the rector's exists in this phase). */
@Component({
  selector: 'app-workspace-pending',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    <section class="page" aria-labelledby="pending-title">
      <header class="page-header">
        <div>
          <h1 id="pending-title">{{ 'ui.pendingHello' | t: { name: firstName() } }}</h1>
          <p>{{ 'ui.pendingSignedIn' | t: { role: role(), university: auth.me()?.university?.name ?? '' } }}</p>
        </div>
      </header>
      <div class="panel empty">
        <strong>{{ 'ui.pendingTitle' | t }}</strong>
        <span>{{ 'ui.pendingBody' | t }}</span>
      </div>
    </section>
  `,
})
export class WorkspacePending {
  protected readonly auth = inject(AuthService);
  protected readonly firstName = computed(() => (this.auth.me()?.user.name ?? '').split(' ')[0]);
  protected readonly role = computed(() => {
    const r = this.auth.me()?.primaryRole;
    return r ? translate(ROLE_KEY[r]).toLowerCase() : '';
  });
}
