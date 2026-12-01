import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, catchError, firstValueFrom, map, of, tap } from 'rxjs';
import { API_BASE_URL } from '../config/api.config';
import { translate } from '../i18n/i18n';
import { ApiErrorBody, IdentifyResult, Me, ROLE_HOME, RoleName } from './auth.models';

/**
 * Session state for the signed-in user. The session itself lives in an
 * HttpOnly cookie set by the API; this service only mirrors /auth/me.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  private readonly state = signal<Me | null | undefined>(undefined);
  /** undefined = not checked yet, null = signed out. */
  readonly me = this.state.asReadonly();
  readonly signedIn = computed(() => !!this.state());
  readonly home = computed(() => {
    const role = this.state()?.primaryRole;
    return role ? ROLE_HOME[role] : '/acceso';
  });

  can(permission: string): boolean {
    return this.state()?.permissions.includes(permission) ?? false;
  }

  /** Loads the session once (route guards call this). */
  async ensureLoaded(): Promise<Me | null> {
    if (this.state() !== undefined) return this.state() ?? null;
    const me = await firstValueFrom(
      this.http.get<Me>(`${this.base}/auth/me`).pipe(catchError(() => of(null))),
    );
    this.state.set(me);
    return me;
  }

  identify(email: string): Observable<IdentifyResult> {
    return this.http.post<IdentifyResult>(`${this.base}/auth/identify`, { email });
  }

  login(email: string, password: string): Observable<Me> {
    return this.http
      .post<Me>(`${this.base}/auth/login`, { email, password })
      .pipe(tap((me) => this.state.set(me)));
  }

  activate(email: string, password: string, activationCode: string | null): Observable<Me> {
    return this.http
      .post<Me>(`${this.base}/auth/activate`, { email, password, activationCode })
      .pipe(tap((me) => this.state.set(me)));
  }

  /** Dev-only: one seeded account per role, to switch between without re-typing a password. 404s in production. */
  devAccounts(): Observable<{ email: string; name: string; role: RoleName }[]> {
    return this.http.get<{ email: string; name: string; role: RoleName }[]>(`${this.base}/auth/dev-accounts`);
  }

  devSwitch(email: string): Observable<Me> {
    return this.http
      .post<Me>(`${this.base}/auth/dev-switch`, { email })
      .pipe(tap((me) => this.state.set(me)));
  }

  /** Admin only: every active account per role, to enter and look around as. */
  impersonationTargets(): Observable<{ email: string; name: string; role: RoleName; scope?: string }[]> {
    return this.http.get<{ email: string; name: string; role: RoleName; scope?: string }[]>(`${this.base}/auth/impersonation-targets`);
  }

  impersonate(email: string): Observable<Me> {
    return this.http
      .post<Me>(`${this.base}/auth/impersonate`, { email })
      .pipe(tap((me) => this.state.set(me)));
  }

  /** Returns to the admin account that entered this one. */
  stopImpersonating(): Observable<Me> {
    return this.http
      .post<Me>(`${this.base}/auth/stop-impersonating`, {})
      .pipe(tap((me) => this.state.set(me)));
  }

  logout(): Observable<void> {
    return this.http.post(`${this.base}/auth/logout`, {}).pipe(
      catchError(() => of(null)),
      tap(() => this.state.set(null)),
      map(() => undefined),
    );
  }
}

/** The API's message, or a plain fallback when the server could not be reached. */
export function apiMessage(err: unknown): string {
  if (err instanceof HttpErrorResponse) {
    const body = err.error as ApiErrorBody | null;
    if (body?.error?.message) return body.error.message;
    if (err.status === 0) return translate('ui.errConnect');
  }
  return translate('ui.errUnexpected');
}

export function apiCode(err: unknown): string | null {
  return err instanceof HttpErrorResponse ? ((err.error as ApiErrorBody | null)?.error?.code ?? null) : null;
}
