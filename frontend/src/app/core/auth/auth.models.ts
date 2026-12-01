export type RoleName = 'rector' | 'decano' | 'director' | 'profesor' | 'estudiante' | 'admisiones' | 'admin';

export interface Me {
  user: { id: string; email: string; name: string };
  university: { name: string; shortName: string; domain: string };
  roles: { role: RoleName; faculty?: { id: string; name: string }; program?: { id: string; name: string } }[];
  primaryRole: RoleName | null;
  permissions: string[];
  /** Set when an admin entered this account to look around: who it was, so the UI can offer to go back. */
  impersonatedBy?: { email: string; name: string };
}

export type IdentifyResult = { next: 'activate'; activationCodeRequired: boolean } | { next: 'password' };

export interface ApiErrorBody {
  error?: { code?: string; message?: string; details?: { fields?: Record<string, string> } };
}

/** Where each role lands after signing in. */
export const ROLE_HOME: Record<RoleName, string> = {
  rector: '/rectoria',
  decano: '/decanato',
  director: '/direccion',
  profesor: '/docencia',
  estudiante: '/estudiante',
  admisiones: '/admisiones',
  admin: '/admin',
};

/** Translation keys for each role's name. */
export const ROLE_KEY: Record<RoleName, string> = {
  rector: 'role.rector',
  decano: 'role.decano',
  director: 'role.director',
  profesor: 'role.profesor',
  estudiante: 'role.estudiante',
  admisiones: 'role.admisiones',
  admin: 'role.admin',
};
