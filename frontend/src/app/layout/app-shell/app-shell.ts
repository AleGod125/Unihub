import { ChangeDetectionStrategy, Component, computed, effect, inject, isDevMode, signal, untracked } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { ROLE_KEY, RoleName } from '../../core/auth/auth.models';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { AuthService } from '../../core/auth/auth.service';
import { LiveMeetingsService } from '../../core/live/live-meetings.service';
import { PeriodService } from '../../core/period/period.service';
import { LiveMeeting } from '../../core/api/academic.models';
import { WORKSPACES } from '../../core/workspace/workspace';
import { NotificationBell } from '../../shared/ui/notification-bell/notification-bell';
import { BrandMark } from '../../shared/ui/brand-mark/brand-mark';
import { PeriodSelect } from '../../shared/ui/period-select/period-select';

export interface NavItem {
  label: string;
  path: string;
  icon: string;
  exact?: boolean;
}

/** Layout of authenticated workspaces: side navigation, period and session. */
@Component({
  selector: 'app-app-shell',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterOutlet, RouterLink, RouterLinkActive, BrandMark, PeriodSelect, NotificationBell, TranslatePipe],
  templateUrl: './app-shell.html',
  styleUrl: './app-shell.scss',
  host: {
    '[class.nav-open]': 'navOpen()',
    '[class.impersonating]': 'impersonatedBy()',
    '(document:keydown.escape)': 'navOpen.set(false)',
  },
})
export class AppShell {
  protected readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  protected readonly periods = inject(PeriodService);

  protected readonly nav: NavItem[] = this.route.snapshot.data['nav'] ?? [];
  protected readonly showPeriod: boolean = this.route.snapshot.data['showPeriod'] ?? false;
  protected readonly navOpen = signal(false);
  private readonly liveService = inject(LiveMeetingsService);
  /** A room I am not hosting just opened: shown once per meeting until dismissed. */
  protected readonly liveToast = signal<LiveMeeting | null>(null);
  private readonly announced = new Set<string>();
  private readonly workspaceRole: RoleName | undefined = this.route.snapshot.data['role'];
  protected readonly base: string = this.workspaceRole ? WORKSPACES[this.workspaceRole].path : '/rectoria';
  protected readonly roleLabel = computed(() => {
    const role = this.workspaceRole ?? this.auth.me()?.primaryRole;
    return role ? ROLE_KEY[role] : '';
  });
  /** Other workspaces this person can switch to (a dean who also teaches, a professor who directs…). */
  protected readonly otherSpaces = computed(() => {
    const roles = new Set((this.auth.me()?.roles ?? []).map((r) => r.role));
    return (Object.keys(WORKSPACES) as RoleName[])
      .filter((role) => roles.has(role) && role !== this.workspaceRole)
      .map((role) => WORKSPACES[role]);
  });
  /** Dev-only: jump into any seeded role without logging out first. */
  protected readonly devAccounts = signal<{ email: string; name: string; role: RoleName }[]>([]);
  /** Admin (or whoever an admin is currently impersonating): jump into any role from anywhere, no detour through /admin. */
  protected readonly adminTargets = signal<{ email: string; name: string; role: RoleName; scope?: string }[]>([]);
  /** Set while an admin is looking around as this account; lets them return without a password. */
  protected readonly impersonatedBy = computed(() => this.auth.me()?.impersonatedBy ?? null);
  protected readonly roleKeys = ROLE_KEY;
  protected readonly initials = computed(() =>
    (this.auth.me()?.user.name ?? '')
      .split(' ')
      .filter(Boolean)
      .slice(0, 2)
      .map((w) => w[0])
      .join('')
      .toUpperCase(),
  );

  constructor() {
    this.liveService.start();
    effect(() => {
      const fresh = this.liveService.live().find((m) => !m.isHost && !this.announced.has(m.id));
      if (!fresh) return;
      untracked(() => {
        this.announced.add(fresh.id);
        this.liveToast.set(fresh);
      });
    });
    if (this.showPeriod) this.periods.load();
    if (isDevMode()) this.auth.devAccounts().subscribe({ next: (accounts) => this.devAccounts.set(accounts), error: () => undefined });
    if (this.auth.can('accounts.impersonate') || this.auth.me()?.impersonatedBy) {
      this.auth.impersonationTargets().subscribe({ next: (accounts) => this.adminTargets.set(accounts), error: () => undefined });
    }
    this.router.events
      .pipe(
        filter((e) => e instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.navOpen.set(false));
  }

  protected signOut(): void {
    this.auth.logout().subscribe(() => this.router.navigateByUrl('/acceso'));
  }

  protected backToAdmin(): void {
    this.auth.stopImpersonating().subscribe(() => this.router.navigateByUrl('/admin'));
  }

  protected switchDev(value: string): void {
    const [email, role] = value.split('|') as [string, RoleName];
    if (!email) return;
    this.auth.devSwitch(email).subscribe(() => this.router.navigateByUrl(WORKSPACES[role].path));
  }

  protected switchAdmin(value: string): void {
    const [email, role] = value.split('|') as [string, RoleName];
    if (!email) return;
    this.auth.impersonate(email).subscribe(() => this.router.navigateByUrl(WORKSPACES[role].path));
  }
}
