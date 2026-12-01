export type ChangeKind = 'percent' | 'points' | 'absolute';

export interface Compared {
  value: number | null;
  previous: number | null;
  change: number | null;
  changeKind: ChangeKind;
}

export interface PersonRef {
  profileId?: string;
  name: string;
  email: string | null;
  userId?: string | null;
}

export interface CompactMetrics {
  students: Compared;
  averageGrade: number | null;
  approvalRate: number | null;
  attendanceRate: number | null;
  desertionRate: number | null;
}

export interface EvolutionPoint {
  period: string;
  students: number;
  averageGrade: number | null;
  approvalRate: number | null;
  desertionRate: number | null;
  attendanceRate: number | null;
}

export interface Overview {
  period: string;
  previousPeriod: string | null;
  isCurrentPeriod: boolean;
  facultyCount: number;
  programCount: number;
  students: Compared;
  newStudents: Compared;
  graduates: Compared;
  professors: Compared;
  averageGrade: Compared;
  approvalRate: Compared;
  attendanceRate: Compared;
  desertionRate: Compared;
  retentionRate: Compared;
  evolution: EvolutionPoint[];
}

export interface FacultySummary {
  id: string;
  name: string;
  code: string;
  isActive: boolean;
  programCount: number;
  dean: PersonRef | null;
  metrics: CompactMetrics;
}

export interface ProgramSummary {
  id: string;
  name: string;
  code: string;
  level: string;
  modality: string;
  shift: string;
  durationSemesters: number;
  isActive: boolean;
  faculty: { id: string; name: string };
  director: PersonRef | null;
  metrics: CompactMetrics;
}

export interface FacultyOverview extends Overview {
  faculty: FacultySummary;
  programs: ProgramSummary[];
}

export interface ProgramOverview extends Overview {
  program: ProgramSummary;
}

export interface DeanCandidate {
  professorId: string;
  name: string;
  email: string;
  sameFaculty: boolean;
  academicDegree: string;
}

/** Same shape as a dean candidate, listed for a program instead of a faculty. */
export type DirectorCandidate = DeanCandidate;

export interface ProfessorHireRequest {
  givenNames: string;
  firstSurname: string;
  secondSurname?: string;
  documentType: string;
  documentNumber: string;
  role: 'profesor' | 'decano' | 'director';
  facultyId?: string;
  programId?: string;
  employment: string;
  academicDegree: string;
  contactEmail?: string;
}

export interface ProfessorHireResult {
  professor: PersonRef;
  activationCode: string;
  email: { status: 'sent' | 'failed' | 'not_configured' | 'no_address'; to: string | null };
  appointment: { role: 'decano' | 'director'; unit: string } | null;
}

export interface CurriculumSubject {
  id: string;
  subjectId: string;
  code: string;
  name: string;
  credits: number;
  isRequired: boolean;
}

export interface SubjectOverviewGroup {
  id: string;
  groupCode: string;
  status: 'borrador' | 'publicado' | 'cerrado';
  modality: string;
  professor: PersonRef | null;
  meetings: { id: string; weekday: number; weekdayLabel: string; startsAt: string; endsAt: string; room: string | null }[];
  enrolled: number;
  capacity: number;
}

export interface SubjectOverview {
  subject: { id: string; code: string; name: string; credits: number; isRequired: boolean; semesterLevel: number };
  period: string;
  groups: SubjectOverviewGroup[];
}

export interface Curriculum {
  programId: string;
  durationSemesters: number;
  totalCredits: number;
  totalSubjects: number;
  levels: { level: number; subjects: CurriculumSubject[] }[];
}

export interface UnitLeader {
  name: string;
  email: string;
  userId: string;
  since: string;
  unit: { type: 'faculty' | 'program'; id: string; name: string; faculty?: string };
  metrics: CompactMetrics;
}

export interface ProfessorPerformance {
  professorId: string;
  userId: string;
  name: string;
  email: string;
  faculty: string;
  academicDegree: string;
  employment: string;
  sections: number;
  students: number;
  averageGrade: number | null;
  approvalRate: number | null;
  attendanceRate: number | null;
}

export interface MoneyBreakdown {
  id: string;
  name: string;
  faculty?: string;
  tuition?: number | null;
  gross: number;
  discounts: number;
  billed: number;
  collected: number;
  outstanding: number;
  collectionRate: number | null;
  charges: number;
}

export interface FinanceOverview {
  period: string;
  previousPeriod: string | null;
  currency: 'COP';
  billed: Compared;
  collected: Compared;
  outstanding: Compared;
  discounts: Compared;
  collectionRate: Compared;
  studentsBilled: number;
  byFaculty: MoneyBreakdown[];
  byProgram: MoneyBreakdown[];
  evolution: { period: string; billed: number; collected: number; collectionRate: number | null }[];
}

export interface StudentRow {
  id: string;
  code: string;
  name: string;
  email: string | null;
  userId: string | null;
  level: number;
  status: 'activo' | 'retirado' | 'graduado' | 'aplazado';
  program: { id: string; name: string };
  faculty: { id: string; name: string };
}

export interface StudentPage {
  total: number;
  page: number;
  perPage: number;
  items: StudentRow[];
}

export interface ChargeRow {
  id: string;
  studentId: string;
  studentName: string;
  studentCode: string;
  program: { id: string; name: string };
  faculty: { id: string; name: string };
  concept: string;
  grossAmount: number;
  discountAmount: number;
  netAmount: number;
  paidAmount: number;
  dueOn: string;
  status: 'pendiente' | 'parcial' | 'pagado';
}

export interface ChargePage {
  total: number;
  page: number;
  perPage: number;
  items: ChargeRow[];
}

export interface TuitionValue {
  programId: string;
  period: string;
  amount: number | null;
}

export const PROGRAM_LEVELS: { value: string; label: string }[] = [
  { value: 'tecnico', label: 'Técnico' },
  { value: 'tecnologo', label: 'Tecnólogo' },
  { value: 'pregrado', label: 'Pregrado' },
  { value: 'especializacion', label: 'Especialización' },
  { value: 'maestria', label: 'Maestría' },
  { value: 'doctorado', label: 'Doctorado' },
];

export const PROGRAM_MODALITIES: { value: string; label: string }[] = [
  { value: 'presencial', label: 'Presencial' },
  { value: 'virtual', label: 'Virtual' },
  { value: 'hibrida', label: 'Híbrida' },
];

export const PROGRAM_SHIFTS: { value: string; label: string }[] = [
  { value: 'diurna', label: 'Diurna' },
  { value: 'nocturna', label: 'Nocturna' },
  { value: 'mixta', label: 'Mixta' },
];

export const SHIFT_LABEL: Record<string, string> = Object.fromEntries(PROGRAM_SHIFTS.map((s) => [s.value, s.label]));

export const IMPORT_ENTITY_TYPES: { value: string; label: string }[] = [
  { value: 'facultades', label: 'Facultades' },
  { value: 'programas', label: 'Programas' },
  { value: 'profesores', label: 'Profesores' },
  { value: 'estudiantes', label: 'Estudiantes' },
  { value: 'decanos', label: 'Decanos' },
  { value: 'directores', label: 'Directores de programa' },
];

export interface ImportField {
  key: string;
  label: string;
  required: boolean;
  auto: boolean;
  help: string | null;
}

export interface ImportSession {
  sessionId: string;
  fields: ImportField[];
}

export interface ImportPreview {
  headers: string[];
  preview: string[][];
  fields: ImportField[];
  suggestedMapping: Record<string, string | null>;
}

export interface ImportRowError {
  row: number;
  message: string;
}

export interface ImportResult {
  created: number;
  failed: number;
  errors: ImportRowError[];
}
