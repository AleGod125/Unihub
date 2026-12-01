import { Routes } from '@angular/router';

export const ADMIN_ROUTES: Routes = [
  { path: '', title: 'Admin · UniHub', loadComponent: () => import('./admin-home').then((m) => m.AdminHome) },
  { path: 'mensajes', title: 'Mensajes · Admin', loadComponent: () => import('../academic/messages/messages').then((m) => m.Messages) },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: () => import('../settings/settings').then((m) => m.Settings) },
];
