import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { Router } from '@angular/router';
import { AuthService } from '../../core/auth/auth.service';
import { ROLE_HOME, ROLE_KEY, RoleName } from '../../core/auth/auth.models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

// Display order; admin itself is excluded by the API.
const ROLE_ORDER: RoleName[] = ['rector', 'decano', 'director', 'profesor', 'estudiante', 'admisiones'];

/** The admin's only page: pick an account and enter it to see UniHub as that role. */
@Component({
  selector: 'app-admin-home',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './admin-home.html',
  styleUrl: './admin-home.scss',
})
export class AdminHome {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  protected readonly roleKeys = ROLE_KEY;
  protected readonly roleOrder = ROLE_ORDER;
  protected readonly data = rxResource({ stream: () => this.auth.impersonationTargets() });

  protected byRole(role: RoleName): { email: string; name: string; role: RoleName; scope?: string }[] {
    return (this.data.value() ?? []).filter((a) => a.role === role);
  }

  protected enter(email: string, role: RoleName): void {
    this.auth.impersonate(email).subscribe(() => this.router.navigateByUrl(ROLE_HOME[role]));
  }
}
