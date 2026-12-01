import { NavItem } from '../../layout/app-shell/app-shell';

/** Rector workspace navigation (icons are 16px stroke paths). */
export const RECTOR_NAV: NavItem[] = [
  { label: 'nav.summary', path: '/rectoria', exact: true, icon: 'M2.5 13.5V8M6.5 13.5V3M10.5 13.5V6M14 13.5H2' },
  { label: 'nav.faculties', path: '/rectoria/facultades', icon: 'M2 6.5 8 3l6 3.5M3.5 7v5.5M6.5 7v5.5M9.5 7v5.5M12.5 7v5.5M2 13.5h12' },
  { label: 'nav.programs', path: '/rectoria/programas', icon: 'M3 3.5h10v9H3zM3 6.5h10M6 9h4' },
  { label: 'nav.people', path: '/rectoria/personas', icon: 'M6 7.5a2.25 2.25 0 1 0 0-4.5 2.25 2.25 0 0 0 0 4.5ZM2 13c0-2.2 1.8-3.5 4-3.5s4 1.3 4 3.5M10.5 3.2a2.2 2.2 0 0 1 0 4.1M12 9.7c1.2.4 2 1.6 2 3.3' },
  { label: 'nav.bulkImport', path: '/rectoria/carga-masiva', icon: 'M8 2.5v7M5 6l3-3.5L11 6M3 11v1.5a1 1 0 0 0 1 1h8a1 1 0 0 0 1-1V11' },
  { label: 'nav.students', path: '/rectoria/estudiantes', icon: 'M2 6 8 3l6 3-6 3-6-3ZM4.5 7.3v3.2C4.5 11.6 6 12.5 8 12.5s3.5-.9 3.5-2V7.3' },
  { label: 'nav.periods', path: '/rectoria/periodos', icon: 'M2.5 3.5h11v10h-11zM2.5 6.5h11M5.5 2v3M10.5 2v3' },
  { label: 'nav.alerts', path: '/rectoria/alertas', icon: 'M8 2.5 14 13H2L8 2.5ZM8 6.5v3M8 11.2h.01' },
  { label: 'nav.messages', path: '/rectoria/mensajes', icon: 'M2.5 4a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 13.5 4v5.5A1.5 1.5 0 0 1 12 11H6.5l-3 2.5V11H4A1.5 1.5 0 0 1 2.5 9.5V4Z' },
  { label: 'nav.finance', path: '/rectoria/finanzas', icon: 'M2.5 4.5h11v7h-11zM8 9.5a1.5 1.5 0 1 0 0-3 1.5 1.5 0 0 0 0 3ZM4.5 6.5v3M11.5 6.5v3' },
];
