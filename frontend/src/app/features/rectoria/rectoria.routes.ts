import { Routes } from '@angular/router';

export const RECTORIA_ROUTES: Routes = [
  { path: '', title: 'Resumen · Rectoría', loadComponent: () => import('./overview/overview').then((m) => m.Overview) },
  { path: 'facultades', title: 'Facultades · Rectoría', loadComponent: () => import('./faculties/faculties').then((m) => m.Faculties) },
  { path: 'facultades/:id', title: 'Facultad · Rectoría', loadComponent: () => import('./faculty-detail/faculty-detail').then((m) => m.FacultyDetail) },
  { path: 'programas', title: 'Programas · Rectoría', loadComponent: () => import('./programs/programs').then((m) => m.Programs) },
  { path: 'programas/:id', title: 'Programa · Rectoría', loadComponent: () => import('./program-detail/program-detail').then((m) => m.ProgramDetail) },
  { path: 'personas', title: 'Personas · Rectoría', loadComponent: () => import('./people/people').then((m) => m.People) },
  { path: 'carga-masiva', title: 'Carga masiva · Rectoría', loadComponent: () => import('./bulk-import/bulk-import').then((m) => m.BulkImport) },
  { path: 'estudiantes', title: 'Estudiantes · Rectoría', loadComponent: () => import('./students/students').then((m) => m.Students) },
  { path: 'estudiantes/:id', title: 'Estudiante · Rectoría', loadComponent: () => import('../academic/student-report/student-report').then((m) => m.StudentReportPage) },
  { path: 'profesores', title: 'Profesores · Rectoría', loadComponent: () => import('../academic/professors/professors').then((m) => m.Professors) },
  { path: 'profesores/:id', title: 'Profesor · Rectoría', loadComponent: () => import('../academic/professor-report/professor-report').then((m) => m.ProfessorReportPage) },
  { path: 'periodos', title: 'Períodos · Rectoría', loadComponent: () => import('./periods/periods').then((m) => m.Periods) },
  { path: 'alertas', title: 'Alertas · Rectoría', loadComponent: () => import('../academic/alerts/alerts').then((m) => m.Alerts) },
  { path: 'mensajes', title: 'Mensajes · Rectoría', loadComponent: () => import('../academic/messages/messages').then((m) => m.Messages) },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: () => import('../settings/settings').then((m) => m.Settings) },
  { path: 'finanzas', title: 'Finanzas · Rectoría', loadComponent: () => import('./finance/finance').then((m) => m.Finance) },
];
