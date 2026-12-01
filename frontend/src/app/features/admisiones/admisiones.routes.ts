import { Routes } from '@angular/router';

export const ADMISIONES_ROUTES: Routes = [
  { path: '', title: 'Admisiones · Inicio', loadComponent: () => import('./admissions-home').then((m) => m.AdmissionsHome) },
  { path: 'nueva', title: 'Nueva admisión · Admisiones', loadComponent: () => import('./new-admission').then((m) => m.NewAdmission) },
  { path: 'registro/:id', title: 'Admisión · Admisiones', loadComponent: () => import('./admission-detail').then((m) => m.AdmissionDetail) },
  { path: 'mensajes', title: 'Mensajes · Admisiones', loadComponent: () => import('../academic/messages/messages').then((m) => m.Messages) },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: () => import('../settings/settings').then((m) => m.Settings) },
];
