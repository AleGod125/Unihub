/** Shapes returned by the academic API (offer, enrolment, teaching, coursework, ratings, messaging). */

export interface Person {
  id?: string;
  userId?: string;
  name: string;
  email: string | null;
}

export interface Slot {
  id?: string;
  weekday: number;
  weekdayLabel: string;
  startsAt: string;
  endsAt: string;
  room: string | null;
}

export interface TimetableEntry extends Slot {
  subject: string;
  sectionId: string;
  groupCode: string;
}

export interface UpcomingClass {
  date: string;
  weekdayLabel: string;
  startsAt: string;
  endsAt: string;
  room: string | null;
  subject: string;
  sectionId: string;
  groupCode: string;
}

export interface AlertReason {
  kind: 'asistencia' | 'rendimiento' | 'entregas' | 'descenso';
  text: string;
  value: number;
}

export interface AlertItem {
  studentId: string;
  name: string;
  code: string;
  program: string;
  level: number;
  reasons: AlertReason[];
}

export interface AlertsPage {
  period: string;
  total: number;
  items: AlertItem[];
  thresholds: { attendanceBelow: number; failingSubjects: number; missingSubmissions: number; gradeDrop: number; passingGrade: number };
}

export interface RatingSummary {
  average: number | null;
  count: number;
  enough: boolean;
  minimum: number;
}

// --- Offer ---------------------------------------------------------------------------

export interface OfferSection {
  id: string;
  subject: { id: string; code: string; name: string; credits: number };
  groupCode: string;
  capacity: number;
  enrolled: number;
  seatsLeft: number;
  status: 'borrador' | 'publicado' | 'cerrado';
  modality: 'presencial' | 'virtual' | 'hibrida';
  professor: Person | null;
  meetings: Slot[];
  level: number | null;
}

export interface ProgramOffer {
  program: { id: string; name: string; code: string };
  period: { id: string; code: string; enrollmentOpen: boolean; editable: boolean };
  canManage: boolean;
  sections: OfferSection[];
  pensum: { subjectId: string; code: string; name: string; credits: number; level: number }[];
  professors: { id: string; name: string; email: string | null; degree: string }[];
}

export interface MeetingDraft {
  weekday: number;
  startsAt: string;
  endsAt: string;
  room?: string | null;
}

// --- Enrolment -------------------------------------------------------------------------

export interface GroupCard {
  id: string;
  subject: { id: string; code: string; name: string; credits: number; level: number | null };
  groupCode: string;
  professor: Person | null;
  modality: string;
  meetings: Slot[];
  capacity: number;
  seatsLeft: number;
}

export interface EnrollmentOffer {
  student: { code: string; level: number; status: string };
  program: { id: string; name: string };
  open: boolean;
  period: { id: string; code: string; startsOn: string } | null;
  subjects: { id: string; code: string; name: string; credits: number; level: number; required: boolean; lost: boolean; groups: GroupCard[] }[];
  confirmed: GroupCard[];
  blocked?: string;
  standing?: Standing;
  allowedLevel?: number;
  /** True for a brand-new student: no picker, the university assigns the first-semester schedule. */
  autoAssigned?: boolean;
}

export type Standing = 'nuevo' | 'promovido' | 'nivelacion' | 'repite';

export interface StandingSubject {
  id: string;
  code: string;
  name: string;
  credits: number;
  level: number;
  required: boolean;
  // perdida: took it and failed · sin_cursar: never took it · pendiente: in progress now
  status: 'aprobada' | 'perdida' | 'sin_cursar' | 'pendiente';
  passed: boolean | null;
}

/** Where a student stands before enrolling: results per subject, what was lost and what advancing costs. */
export interface EnrollmentStanding {
  level: number;
  nextLevel: number;
  allowedLevel: number;
  standing: Standing;
  lastPeriod: { code: string } | null;
  subjects: StandingSubject[];
  lost: StandingSubject[];
  /** Required subjects of earlier semesters recognised by the student's prior history (a count, never grades). */
  credited: number;
  maxNivelacion: number;
  pricePerCredit: number;
  extraAmount: number;
  creditsLost: number;
  canAdvance: boolean;
  message: string;
  dueOn: string | null;
}

// --- Teaching -----------------------------------------------------------------------------

export interface SectionDetail {
  id: string;
  subject: { id: string; code: string; name: string; credits: number };
  groupCode: string;
  program: { id: string; name: string };
  period: { id: string; code: string; isCurrent: boolean; endsOn: string };
  professor: Person | null;
  modality: string;
  status: string;
  capacity: number;
  enrolled: number;
  meetings: Slot[];
  canTeach: boolean;
}

export interface RosterRow {
  enrollmentId: string;
  studentId: string;
  code: string;
  name: string;
  email: string | null;
  average: number | null;
  finalGrade: number | null;
  attendanceRate: number | null;
  absences: number;
  atRisk: boolean;
}

export interface AssessmentRow {
  id: string;
  name: string;
  description: string | null;
  weight: number;
  dueOn: string | null;
  isPublished: boolean;
}

export interface Gradebook {
  assessments: AssessmentRow[];
  totalWeight: number;
  students: RosterRow[];
  scores: Record<string, Record<string, number>>;
  canEdit: boolean;
}

export interface ClassSessionRow {
  id: string;
  date: string;
  topic: string | null;
  recorded: number;
  absent: number;
}

export type AttendanceStatus = 'presente' | 'ausente' | 'tarde' | 'justificada';

export interface AttendanceSheet {
  id: string;
  date: string;
  topic: string | null;
  canEdit: boolean;
  students: { enrollmentId: string; code: string; name: string; status: AttendanceStatus | null }[];
}

export interface MeetingRow {
  id: string;
  sectionId?: string;
  title: string;
  description: string | null;
  startsAt: string;
  durationMinutes: number;
  mode: 'presencial' | 'enlace' | 'integrada';
  location: string | null;
  joinUrl: string | null;
  status: 'programada' | 'cancelada';
}

export interface FileRef {
  id: string;
  name: string;
  size: number;
  contentType: string;
}

export interface SubmissionView {
  id: string;
  textAnswer: string | null;
  submittedAt: string;
  late: boolean;
  status: 'entregada' | 'revisada';
  score: number | null;
  feedback: string | null;
  reviewedAt: string | null;
  files: FileRef[];
}

export interface ActivityView {
  id: string;
  sectionId: string;
  kind: 'tarea' | 'proyecto' | 'material';
  /** Corte 1-3; null is the course's "General" space. */
  cut: number | null;
  title: string;
  description: string | null;
  instructions: string | null;
  publishAt: string | null;
  dueAt: string | null;
  maxScore: number | null;
  status: 'borrador' | 'publicada';
  acceptsFiles: boolean;
  acceptsText: boolean;
  files: FileRef[];
  submissions?: number;
  pendingReview?: number;
  mySubmission?: SubmissionView | null;
  subject?: string;
  groupCode?: string;
}

export interface ActivitySubmissions {
  activity: ActivityView;
  students: { enrollmentId: string; code: string; name: string; submission: SubmissionView | null }[];
  summary: { submitted: number; reviewed: number; late: number; missing: number | null };
}

export interface TeachingGroup {
  id: string;
  subject: string;
  code: string;
  groupCode: string;
  program: string;
  students: number;
  status: string;
  average: number | null;
  recentAttendance: number | null;
  meetings: Slot[];
}

export interface TeachingDashboard {
  period: { code: string; endsOn: string } | null;
  groups: TeachingGroup[];
  timetable: TimetableEntry[];
  nextClasses: UpcomingClass[];
  toReview: { activityId: string; title: string; sectionId: string; pending: number }[];
  deadlines: { activityId: string; title: string; dueAt: string; sectionId: string }[];
  meetings: { id: string; title: string; startsAt: string; mode: string; sectionId: string }[];
  alerts: AlertsPage | null;
  ratings?: RatingSummary;
}

// --- Student ------------------------------------------------------------------------------

export interface StudentCourse {
  sectionId: string;
  subject: string;
  code: string;
  credits: number;
  groupCode: string;
  professor: Person | null;
  average: number | null;
  attendanceRate: number | null;
}

export interface StudentDashboard {
  student: { code: string; level: number; status: string };
  program: { id: string; name: string };
  period: { code: string; endsOn: string } | null;
  courses: StudentCourse[];
  timetable: TimetableEntry[];
  nextClasses: UpcomingClass[];
  pendingActivities: { id: string; title: string; kind: string; dueAt: string; subject: string; sectionId: string }[];
  upcomingMeetings: { id: string; title: string; startsAt: string; mode: string; joinUrl: string | null; location: string | null; subject: string; sectionId: string }[];
  recentGrades: { assessment: string; score: number; weight: number; subject: string; sectionId: string }[];
  semesterAverage: number | null;
  attendanceRate: number | null;
  alerts: AlertReason[];
  progress: { creditsPassed: number; creditsTotal: number; percent: number | null };
  enrollmentOpen: { code: string } | null;
  pendingRatings: number;
  passingGrade: number;
}

export interface CourseSpace {
  section: {
    id: string;
    groupCode: string;
    modality: string;
    subject: { code: string; name: string; credits: number };
    program: string;
    period: string;
    isCurrent: boolean;
    professor: Person | null;
    meetings: Slot[];
  };
  grades: { id: string; name: string; description: string | null; weight: number; dueOn: string | null; score: number | null }[];
  average: number | null;
  finalGrade: number | null;
  passed: boolean | null;
  attendance: { rate: number | null; absences: number; sessions: { date: string; status: AttendanceStatus }[] };
  activities: ActivityView[];
  meetings: MeetingRow[];
  passingGrade: number;
}

export interface HistoryPeriod {
  period: string;
  isCurrent: boolean;
  level: number | null;
  status: string | null;
  gpa: number | null;
  creditsAttempted: number | null;
  creditsPassed: number | null;
  subjects: { sectionId: string; name: string; code: string; credits: number; finalGrade: number | null; passed: boolean | null }[];
}

export interface ProgressMap {
  summary: { creditsPassed: number; creditsTotal: number; percent: number | null };
  levels: {
    level: number;
    subjects: { code: string; name: string; credits: number; required: boolean; status: 'aprobada' | 'cursando' | 'no_aprobada' | 'pendiente'; finalGrade: number | null }[];
  }[];
}

export interface PendingRating {
  professor: Person;
  period: { id: string; code: string };
  subjects: string[];
}

// --- Reports -------------------------------------------------------------------------------

export interface StudentReport {
  id: string;
  userId: string | null;
  name: string;
  email: string | null;
  code: string;
  program: { id: string; name: string };
  faculty: { id: string; name: string };
  level: number;
  status: string;
  period: string;
  subjects: (StudentCourse & { finalGrade: number | null })[];
  timetable: TimetableEntry[];
  semesterAverage: number | null;
  evolution: { period: string; level: number; status: string; gpa: number | null; creditsAttempted: number; creditsPassed: number }[];
  alerts: AlertReason[];
}

export interface ProfessorRow {
  id: string;
  userId: string | null;
  name: string;
  email: string | null;
  degree: string;
  employment: string;
  sections: number;
  students: number;
  weeklyHours: number;
  subjects: string[];
  programs: string[];
  rating: RatingSummary | null;
}

export interface ProfessorRatings {
  professor: Person;
  overall: RatingSummary;
  byPeriod: { period: string; count: number; average: number | null; enough: boolean }[];
  note: string;
}

export interface ProfessorReport {
  id: string;
  userId: string | null;
  name: string;
  email: string | null;
  faculty: { id: string; name: string };
  degree: string;
  employment: string;
  hiredOn: string;
  period: string;
  sections: { id: string; subject: string; code: string; groupCode: string; program: string; students: number; finalAverage: number | null; status: string; meetings: Slot[] }[];
  ratings: ProfessorRatings | null;
}

export interface ProgramInsights {
  program: { id: string; name: string; faculty: string };
  director: { name: string; email: string; userId: string } | null;
  period: string;
  distribution: { level: number; students: number }[];
  activeGroups: number;
  subjectsOffered: number;
  professorsTeaching: number;
  difficultSubjects: { period: string | null; items: { subject: string; students: number; failRate: number; average: number | null }[] };
  topRated: { id: string; name: string; average: number; count: number }[];
  ratingsNote: string;
  alerts: AlertsPage;
}

export interface DirectorRow {
  program: { id: string; name: string; code: string };
  director: { name: string; email: string; userId: string } | null;
}

// --- Communication ----------------------------------------------------------------------------

export interface Contact {
  userId: string;
  name: string;
  email: string | null;
  roles: string[];
}

export interface ConversationSummary {
  id: string;
  kind: 'privada' | 'grupo';
  title: string;
  sectionId: string | null;
  participants: Contact[];
  memberCount: number;
  lastMessage: { body: string; createdAt: string; mine: boolean } | null;
  unread: number;
}

export interface ChatMessage {
  id: string;
  body: string;
  createdAt: string;
  mine: boolean;
  sender: string;
}

export interface NotificationFeed {
  unread: number;
  unreadMessages: number;
  items: { id: string; kind: string; title: string; body: string | null; link: string | null; createdAt: string; read: boolean }[];
}

export interface PeriodRow {
  id: string;
  code: string;
  startsOn: string;
  endsOn: string;
  isCurrent: boolean;
  hasData: boolean;
  enrollmentOpen: boolean;
}

/** Access info for a UniHub video room (GET /meetings/:id). */
export interface RoomInfo extends MeetingRow {
  subject: string;
  groupCode: string;
  hostName: string | null;
  role: 'host' | 'student' | 'guest';
  canJoin: boolean;
  reason: 'not_open_yet' | 'ended' | 'cancelled' | null;
  opensAt: string;
  closesAt: string;
}

/** A room that is on right now in one of my groups (GET /me/live). */
export interface LiveMeeting {
  id: string;
  title: string;
  sectionId: string;
  subject: string;
  groupCode: string;
  hostName: string | null;
  startsAt: string;
  durationMinutes: number;
  joinUrl: string;
  isHost: boolean;
}

export interface GradeCard {
  enrollmentId: string;
  sectionId: string;
  subject: { code: string; name: string; credits: number };
  professor: { name: string } | null;
  period: { id: string; code: string; isCurrent: boolean };
  status: 'en_curso' | 'finalizada';
  absences: number;
  assessments: { id: string; name: string; weight: number; score: number | null }[];
  accumulated: number | null;
  finalGrade: number | null;
  passed: boolean | null;
  observation: string | null;
}

export interface GradeReport {
  programName: string;
  passingGrade: number;
  cumulativeAverage: number | null;
  periodAverage: number | null;
  periods: { id: string; code: string; isCurrent: boolean }[];
  subjects: GradeCard[];
}

export interface StudentSchedule {
  periods: { id: string; code: string; isCurrent: boolean; enrollmentOpen: boolean; enrolled: boolean }[];
  selectedId: string | null;
  timetable: { weekday: number; startsAt: string; endsAt: string; room: string | null; subject: string; sectionId: string; groupCode: string }[];
  courses: {
    sectionId: string; subject: string; code: string; credits: number; groupCode: string;
    professor: { name: string } | null;
    meetings: { weekday: number; startsAt: string; endsAt: string; room: string | null }[];
  }[];
  credits: number;
}
