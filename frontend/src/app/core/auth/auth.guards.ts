import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { RoleName } from './auth.models';
import { AuthService } from './auth.service';

// Dependencies are injected before the first `await`: after it, the injection
// context is gone.

/** Signed-in users only; others go to /acceso. The API enforces permissions regardless. */
export const authGuard: CanActivateFn = async () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const me = await auth.ensureLoaded();
  return me ? true : router.createUrlTree(['/acceso']);
};

export function roleGuard(role: RoleName): CanActivateFn {
  return async () => {
    const auth = inject(AuthService);
    const router = inject(Router);
    const me = await auth.ensureLoaded();
    if (!me) return router.createUrlTree(['/acceso']);
    return me.roles.some((r) => r.role === role) ? true : router.createUrlTree([auth.home()]);
  };
}

/** Signed-in users skip the access page. */
export const guestGuard: CanActivateFn = async () => {
  const auth = inject(AuthService);
  const router = inject(Router);
  const me = await auth.ensureLoaded();
  return me ? router.createUrlTree([auth.home()]) : true;
};
