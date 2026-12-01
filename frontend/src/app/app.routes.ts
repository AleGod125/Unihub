import { inject } from '@angular/core';
import { Router, Routes } from '@angular/router';
import { AuthService } from './core/auth/auth.service';
import { authGuard, guestGuard, roleGuard } from './core/auth/auth.guards';
import { DEAN_NAV, DIRECTOR_NAV, STUDENT_NAV, TEACHER_NAV } from './features/academic/navs';
import { ADMISIONES_NAV } from './features/admisiones/admisiones.nav';
import { ADMIN_NAV } from './features/admin/admin.nav';
import { RECTOR_NAV } from './features/rectoria/rectoria.nav';

/**
 * Route map.
 * - Public surfaces (landing, access) live under PublicShell.
 * - Each role gets its own workspace under AppShell, guarded by role. The API
 *   enforces the same rules: guards only decide what the browser shows.
 */
export const routes: Routes = [
  {
    path: 'admin',
    canActivate: [roleGuard('admin')],
    data: { nav: ADMIN_NAV, showPeriod: false, role: 'admin' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/admin/admin.routes').then((m) => m.ADMIN_ROUTES),
  },
  {
    path: 'rectoria',
    canActivate: [roleGuard('rector')],
    data: { nav: RECTOR_NAV, showPeriod: true, role: 'rector' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/rectoria/rectoria.routes').then((m) => m.RECTORIA_ROUTES),
  },
  {
    path: 'decanato',
    canActivate: [roleGuard('decano')],
    data: { nav: DEAN_NAV, showPeriod: true, role: 'decano' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/academic/workspace.routes').then((m) => m.DEAN_ROUTES),
  },
  {
    path: 'direccion',
    canActivate: [roleGuard('director')],
    data: { nav: DIRECTOR_NAV, showPeriod: true, role: 'director' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/academic/workspace.routes').then((m) => m.DIRECTOR_ROUTES),
  },
  {
    path: 'docencia',
    canActivate: [roleGuard('profesor')],
    data: { nav: TEACHER_NAV, showPeriod: true, role: 'profesor' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/academic/workspace.routes').then((m) => m.TEACHER_ROUTES),
  },
  {
    path: 'estudiante',
    canActivate: [roleGuard('estudiante')],
    data: { nav: STUDENT_NAV, showPeriod: false, role: 'estudiante' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/academic/workspace.routes').then((m) => m.STUDENT_ROUTES),
  },
  {
    path: 'admisiones',
    canActivate: [roleGuard('admisiones')],
    data: { nav: ADMISIONES_NAV, showPeriod: false, role: 'admisiones' },
    loadComponent: () => import('./layout/app-shell/app-shell').then((m) => m.AppShell),
    loadChildren: () => import('./features/admisiones/admisiones.routes').then((m) => m.ADMISIONES_ROUTES),
  },
  {
    // Invitation link: no account, the link itself is the credential (checked by the API on every call).
    path: 'sala/invitado/:token',
    title: 'Sala · UniHub',
    loadComponent: () => import('./features/sala/room').then((m) => m.Room),
  },
  {
    path: 'sala/:id',
    title: 'Sala · UniHub',
    canActivate: [authGuard],
    loadComponent: () => import('./features/sala/room').then((m) => m.Room),
  },
  // Old placeholder address for non-rector roles: send people to their real workspace.
  {
    path: 'espacio',
    children: [],
    canActivate: [
      async () => {
        const auth = inject(AuthService);
        const router = inject(Router);
        const me = await auth.ensureLoaded();
        return router.createUrlTree([me ? auth.home() : '/acceso']);
      },
    ],
  },
  {
    path: '',
    loadComponent: () => import('./layout/public-shell/public-shell').then((m) => m.PublicShell),
    children: [
      {
        path: '',
        title: 'UniHub · Plataforma universitaria',
        loadComponent: () => import('./features/landing/landing').then((m) => m.Landing),
      },
      {
        path: 'acceso',
        title: 'Entrar · UniHub',
        canActivate: [guestGuard],
        loadComponent: () =>
          import('./features/auth/access-page/access-page').then((m) => m.AccessPage),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
