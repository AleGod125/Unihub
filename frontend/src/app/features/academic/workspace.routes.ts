import { Routes } from '@angular/router';

const studentReport = () => import('./student-report/student-report').then((m) => m.StudentReportPage);
const messages = () => import('./messages/messages').then((m) => m.Messages);
const alerts = () => import('./alerts/alerts').then((m) => m.Alerts);
const professors = () => import('./professors/professors').then((m) => m.Professors);
const professorReport = () => import('./professor-report/professor-report').then((m) => m.ProfessorReportPage);
const programs = () => import('../rectoria/programs/programs').then((m) => m.Programs);
const students = () => import('../rectoria/students/students').then((m) => m.Students);
const settings = () => import('../settings/settings').then((m) => m.Settings);
const finance = () => import('../rectoria/finance/finance').then((m) => m.Finance);
const programView = () => import('./program-view/program-view').then((m) => m.ProgramView);

export const DEAN_ROUTES: Routes = [
  { path: '', title: 'Facultad · Decanatura', loadComponent: () => import('../decanato/dean-home').then((m) => m.DeanHome) },
  { path: 'programas', title: 'Programas · Decanatura', loadComponent: programs },
  { path: 'programas/:id', title: 'Programa · Decanatura', loadComponent: programView },
  { path: 'profesores', title: 'Profesores · Decanatura', loadComponent: professors },
  { path: 'profesores/:id', title: 'Profesor · Decanatura', loadComponent: professorReport },
  { path: 'estudiantes', title: 'Estudiantes · Decanatura', loadComponent: students },
  { path: 'estudiantes/:id', title: 'Estudiante · Decanatura', loadComponent: studentReport },
  { path: 'finanzas', title: 'Finanzas · Decanatura', loadComponent: finance },
  { path: 'alertas', title: 'Alertas · Decanatura', loadComponent: alerts },
  { path: 'mensajes', title: 'Mensajes · Decanatura', loadComponent: messages },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: settings },
];

export const DIRECTOR_ROUTES: Routes = [
  { path: '', title: 'Programa · Dirección', loadComponent: programView },
  { path: 'oferta', title: 'Oferta y horarios · Dirección', loadComponent: () => import('../direccion/offer-builder').then((m) => m.OfferBuilder) },
  { path: 'programas/:id', title: 'Programa · Dirección', loadComponent: programView },
  { path: 'profesores', title: 'Profesores · Dirección', loadComponent: professors },
  { path: 'profesores/:id', title: 'Profesor · Dirección', loadComponent: professorReport },
  { path: 'estudiantes', title: 'Estudiantes · Dirección', loadComponent: students },
  { path: 'estudiantes/:id', title: 'Estudiante · Dirección', loadComponent: studentReport },
  { path: 'finanzas', title: 'Finanzas · Dirección', loadComponent: finance },
  { path: 'alertas', title: 'Alertas · Dirección', loadComponent: alerts },
  { path: 'mensajes', title: 'Mensajes · Dirección', loadComponent: messages },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: settings },
];

export const TEACHER_ROUTES: Routes = [
  { path: '', title: 'Docencia', loadComponent: () => import('../docencia/teaching-home').then((m) => m.TeachingHome) },
  { path: 'grupos', title: 'Mis cursos · Docencia', loadComponent: () => import('../docencia/groups-list/groups-list').then((m) => m.GroupsList) },
  { path: 'grupos/:id', title: 'Curso · Docencia', loadComponent: () => import('../docencia/group/group-workspace').then((m) => m.GroupWorkspace) },
  { path: 'actividades/:id', title: 'Actividad · Docencia', loadComponent: () => import('../docencia/activity-review').then((m) => m.ActivityReview) },
  { path: 'estudiantes/:id', title: 'Estudiante · Docencia', loadComponent: studentReport },
  { path: 'alertas', title: 'Alertas · Docencia', loadComponent: alerts },
  { path: 'mensajes', title: 'Mensajes · Docencia', loadComponent: messages },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: settings },
];

export const STUDENT_ROUTES: Routes = [
  { path: '', title: 'Inicio · Estudiante', loadComponent: () => import('../estudiante/student-home').then((m) => m.StudentHome) },
  { path: 'cursos', title: 'Mis cursos · Estudiante', loadComponent: () => import('../estudiante/my-courses/my-courses').then((m) => m.MyCourses) },
  { path: 'horario', title: 'Horario · Estudiante', loadComponent: () => import('../estudiante/schedule/schedule').then((m) => m.Schedule) },
  { path: 'matricula', title: 'Matrícula · Estudiante', loadComponent: () => import('../estudiante/enrollment-standing').then((m) => m.EnrollmentStanding) },
  { path: 'matricula/asignaturas', title: 'Asignaturas y horario · Estudiante', loadComponent: () => import('../estudiante/enrollment-builder').then((m) => m.EnrollmentBuilder) },
  { path: 'asignaturas/:id', title: 'Asignatura · Estudiante', loadComponent: () => import('../estudiante/course-space').then((m) => m.CourseSpace) },
  { path: 'asignaturas/:id/actividades/:activityId', title: 'Actividad · Estudiante', loadComponent: () => import('../estudiante/activity-page').then((m) => m.ActivityPage) },
  { path: 'historial', title: 'Historial · Estudiante', loadComponent: () => import('../estudiante/academic-record').then((m) => m.AcademicRecord) },
  { path: 'notas', title: 'Notas · Estudiante', loadComponent: () => import('../estudiante/grades/grades').then((m) => m.Grades) },
  { path: 'valoraciones', title: 'Valorar profesores · Estudiante', loadComponent: () => import('../estudiante/ratings').then((m) => m.Ratings) },
  { path: 'mensajes', title: 'Mensajes · Estudiante', loadComponent: messages },
  { path: 'configuracion', title: 'Configuración · UniHub', loadComponent: settings },
];
