/** Content of the public landing. Every text is an i18n key ('pub.*', core/i18n/messages/public.ts); no invented data. */

const keys = (prefix: string, count: number) => Array.from({ length: count }, (_, i) => `${prefix}${i}`);

export const STUDENT_QUESTIONS = keys('pub.q.', 6);

export const TODAY_SYSTEMS = keys('pub.sys.', 4).map((k) => ({ name: `${k}.name`, holds: `${k}.holds` }));

export const PILLARS = [
  { name: 'pub.pillar.0.name', summary: 'pub.pillar.0.summary', items: keys('pub.pillar.0.i', 5) },
  { name: 'pub.pillar.1.name', summary: 'pub.pillar.1.summary', items: keys('pub.pillar.1.i', 4) },
  { name: 'pub.pillar.2.name', summary: 'pub.pillar.2.summary', items: keys('pub.pillar.2.i', 3) },
];

/** The institutional chain UniHub models, from widest to narrowest. */
export const STRUCTURE = keys('pub.struct.', 10);

export interface Role {
  id: string;
  name: string;
  scope: string;
  /** Index in STRUCTURE where this role's visibility starts. */
  from: number;
  manages: string[];
}

const role = (id: string, from: number, manages: number): Role => ({
  id,
  name: `pub.role.${id}.name`,
  scope: `pub.role.${id}.scope`,
  from,
  manages: keys(`pub.role.${id}.m`, manages),
});

export const ROLES: Role[] = [
  role('rector', 0, 4),
  role('decano', 1, 4),
  role('director', 2, 4),
  role('profesor', 5, 3),
  role('estudiante', 7, 4),
];

export const INDICATORS = keys('pub.ind.', 6);

export type ModuleId = 'home' | 'schedule' | 'courses' | 'tasks' | 'grades' | 'enrollment' | 'payments' | 'notices' | 'meetings';

/** Platform modules, shown in the illustrative product frame (structure, not data). */
export const MODULES: { id: ModuleId; label: string }[] = (
  ['home', 'schedule', 'courses', 'tasks', 'grades', 'enrollment', 'payments', 'notices', 'meetings'] as const
).map((id) => ({ id, label: `pub.mod.${id}` }));
