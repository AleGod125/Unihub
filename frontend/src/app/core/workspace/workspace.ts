import { inject } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { RoleName } from '../auth/auth.models';

/** Each role works in its own space; the same pages are shared where the data is the same. */
export const WORKSPACES: Record<RoleName, { path: string; label: string }> = {
  rector: { path: '/rectoria', label: 'space.rector' },
  decano: { path: '/decanato', label: 'space.decano' },
  director: { path: '/direccion', label: 'space.director' },
  profesor: { path: '/docencia', label: 'space.profesor' },
  estudiante: { path: '/estudiante', label: 'space.estudiante' },
  admisiones: { path: '/admisiones', label: 'space.admisiones' },
  admin: { path: '/admin', label: 'space.admin' },
};

/** The workspace root of the current page ("/decanato", "/rectoria"…), so shared pages link inside it. */
export function injectWorkspaceBase(): string {
  const root = inject(ActivatedRoute).snapshot.pathFromRoot.find((r) => r.routeConfig?.path);
  return '/' + (root?.routeConfig?.path?.split('/')[0] || 'rectoria');
}
