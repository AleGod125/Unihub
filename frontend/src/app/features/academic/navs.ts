import { NavItem } from '../../layout/app-shell/app-shell';

// 16px stroke icons, shared across workspaces.
const I = {
  home: 'M2.5 13.5V8M6.5 13.5V3M10.5 13.5V6M14 13.5H2',
  programs: 'M3 3.5h10v9H3zM3 6.5h10M6 9h4',
  people: 'M6 7.5a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5ZM2 13c0-2.2 1.8-3.5 4-3.5s4 1.3 4 3.5M10.5 3.2a2.2 2.2 0 0 1 0 4.1M12 9.7c1.2.4 2 1.6 2 3.3',
  students: 'M2 6 8 3l6 3-6 3-6-3ZM4.5 7.3v3.2C4.5 11.6 6 12.5 8 12.5s3.5-.9 3.5-2V7.3',
  alerts: 'M8 2.5 14 13H2L8 2.5ZM8 6.5v3M8 11.2h.01',
  messages: 'M2.5 4a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 13.5 4v5.5A1.5 1.5 0 0 1 12 11H6.5l-3 2.5V11H4A1.5 1.5 0 0 1 2.5 9.5V4Z',
  offer: 'M2.5 3.5h11v10h-11zM2.5 6.5h11M5.5 2v3M10.5 2v3M5 9h2M9 9h2M5 11h2',
  calendar: 'M2.5 3.5h11v10h-11zM2.5 6.5h11M5.5 2v3M10.5 2v3',
  record: 'M4 2.5h6l2.5 2.5v8.5H4zM10 2.5V5h2.5M6 8h4M6 10.5h4',
  star: 'M8 1.8l1.8 3.8 4.2.5-3.1 2.9.8 4.1L8 11l-3.7 2.1.8-4.1L2 6.1l4.2-.5L8 1.8Z',
  enroll: 'M3 3.5h10v9H3zM6 8l1.6 1.6L10.5 6.7',
  courses: 'M3 3h7a2 2 0 0 1 2 2v8.5H5a2 2 0 0 1-2-2V3ZM5 3v8.5M12 13.5H5',
  grades: 'M4 2.5h8v11H4zM6.5 6h3M6.5 8.5h3M6.5 11h1.5',
  finance: 'M2.5 4.5h11v7h-11zM8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3ZM4.5 6.5v3M11.5 6.5v3',
};

export const DEAN_NAV: NavItem[] = [
  { label: 'nav.faculty', path: '/decanato', exact: true, icon: I.home },
  { label: 'nav.programs', path: '/decanato/programas', icon: I.programs },
  { label: 'nav.professors', path: '/decanato/profesores', icon: I.people },
  { label: 'nav.students', path: '/decanato/estudiantes', icon: I.students },
  { label: 'nav.finance', path: '/decanato/finanzas', icon: I.finance },
  { label: 'nav.alerts', path: '/decanato/alertas', icon: I.alerts },
  { label: 'nav.messages', path: '/decanato/mensajes', icon: I.messages },
];

export const DIRECTOR_NAV: NavItem[] = [
  { label: 'nav.program', path: '/direccion', exact: true, icon: I.home },
  { label: 'nav.offer', path: '/direccion/oferta', icon: I.offer },
  { label: 'nav.professors', path: '/direccion/profesores', icon: I.people },
  { label: 'nav.students', path: '/direccion/estudiantes', icon: I.students },
  { label: 'nav.finance', path: '/direccion/finanzas', icon: I.finance },
  { label: 'nav.alerts', path: '/direccion/alertas', icon: I.alerts },
  { label: 'nav.messages', path: '/direccion/mensajes', icon: I.messages },
];

export const TEACHER_NAV: NavItem[] = [
  { label: 'nav.home', path: '/docencia', exact: true, icon: I.home },
  { label: 'nav.myCourses', path: '/docencia/grupos', icon: I.courses },
  { label: 'nav.alerts', path: '/docencia/alertas', icon: I.alerts },
  { label: 'nav.messages', path: '/docencia/mensajes', icon: I.messages },
];

export const STUDENT_NAV: NavItem[] = [
  { label: 'nav.home', path: '/estudiante', exact: true, icon: I.home },
  { label: 'nav.myCourses', path: '/estudiante/cursos', icon: I.courses },
  { label: 'nav.schedule', path: '/estudiante/horario', icon: I.calendar },
  { label: 'nav.enrollment', path: '/estudiante/matricula', icon: I.enroll },
  { label: 'nav.record', path: '/estudiante/historial', icon: I.record },
  { label: 'nav.grades', path: '/estudiante/notas', icon: I.grades },
  { label: 'nav.rateProfessors', path: '/estudiante/valoraciones', icon: I.star },
  { label: 'nav.messages', path: '/estudiante/mensajes', icon: I.messages },
];

export const SHARED_ICONS = I;
