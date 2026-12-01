import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, map } from 'rxjs';
import { API_BASE_URL } from '../config/api.config';
import {
  ActivitySubmissions,
  ActivityView,
  AlertsPage,
  AttendanceSheet,
  AttendanceStatus,
  ChatMessage,
  ClassSessionRow,
  Contact,
  ConversationSummary,
  CourseSpace,
  DirectorRow,
  EnrollmentOffer,
  EnrollmentStanding,
  Gradebook,
  GradeReport,
  HistoryPeriod,
  LiveMeeting,
  MeetingDraft,
  MeetingRow,
  NotificationFeed,
  OfferSection,
  PendingRating,
  PeriodRow,
  ProfessorRatings,
  ProfessorReport,
  ProfessorRow,
  ProgramInsights,
  ProgramOffer,
  ProgressMap,
  RoomInfo,
  RosterRow,
  SectionDetail,
  StudentDashboard,
  StudentReport,
  SubmissionView,
  TeachingDashboard, StudentSchedule } from './academic.models';

type Params = Record<string, string | number | null | undefined>;

/** Typed client for the academic operation of every role. */
@Injectable({ providedIn: 'root' })
export class AcademicApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  private params(values: Params): HttpParams {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(values)) {
      if (value !== null && value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return params;
  }

  // Periods
  periods(): Observable<PeriodRow[]> {
    return this.http.get<PeriodRow[]>(`${this.base}/periods`);
  }
  createPeriod(code: string): Observable<PeriodRow> {
    return this.http.post<PeriodRow>(`${this.base}/periods`, { code });
  }
  setEnrollment(code: string, enrollmentOpen: boolean): Observable<PeriodRow> {
    return this.http.patch<PeriodRow>(`${this.base}/periods/${code}`, { enrollmentOpen });
  }

  // Offer
  offer(programId: string, period: string): Observable<ProgramOffer> {
    return this.http.get<ProgramOffer>(`${this.base}/offer`, { params: this.params({ programId, period }) });
  }
  createSection(body: { programId: string; period: string; subjectId: string; capacity: number; professorId: string | null; modality: string; meetings: MeetingDraft[] }): Observable<OfferSection> {
    return this.http.post<OfferSection>(`${this.base}/offer/sections`, body);
  }
  updateSection(id: string, body: Partial<{ capacity: number; professorId: string | null; modality: string; meetings: MeetingDraft[] }>): Observable<OfferSection> {
    return this.http.patch<OfferSection>(`${this.base}/offer/sections/${id}`, body);
  }
  publishSection(id: string): Observable<OfferSection> {
    return this.http.post<OfferSection>(`${this.base}/offer/sections/${id}/publish`, {});
  }
  deleteSection(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/offer/sections/${id}`);
  }

  // Enrolment
  enrollmentOffer(): Observable<EnrollmentOffer> {
    return this.http.get<EnrollmentOffer>(`${this.base}/enrollment/offer`);
  }
  enrollmentStanding(): Observable<EnrollmentStanding> {
    return this.http.get<EnrollmentStanding>(`${this.base}/me/enrollment/standing`);
  }
  validateEnrollment(sectionIds: string[]): Observable<{ valid: boolean; problems: string[] }> {
    return this.http.post<{ valid: boolean; problems: string[] }>(`${this.base}/enrollment/validate`, { sectionIds });
  }
  confirmEnrollment(
    sectionIds: string[],
  ): Observable<{ period: string; sections: number; credits: number; extraAmount: number; autoAssigned?: boolean }> {
    return this.http.post<{ period: string; sections: number; credits: number; extraAmount: number; autoAssigned?: boolean }>(
      `${this.base}/enrollment/confirm`,
      { sectionIds },
    );
  }

  // Sections and teaching
  section(id: string): Observable<SectionDetail> {
    return this.http.get<SectionDetail>(`${this.base}/sections/${id}`);
  }
  roster(id: string): Observable<RosterRow[]> {
    return this.http.get<RosterRow[]>(`${this.base}/sections/${id}/students`);
  }
  gradebook(id: string): Observable<Gradebook> {
    return this.http.get<Gradebook>(`${this.base}/sections/${id}/gradebook`);
  }
  createAssessment(sectionId: string, body: { name: string; description?: string | null; weight: number; dueOn?: string | null }): Observable<{ id: string }> {
    return this.http.post<{ id: string }>(`${this.base}/sections/${sectionId}/assessments`, body);
  }
  deleteAssessment(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/assessments/${id}`);
  }
  saveGrades(assessmentId: string, grades: { enrollmentId: string; score: number | null }[], reason?: string): Observable<{ changed: number }> {
    return this.http.put<{ changed: number }>(`${this.base}/assessments/${assessmentId}/grades`, { grades, reason: reason || null });
  }
  publishAssessment(id: string): Observable<void> {
    return this.http.post<void>(`${this.base}/assessments/${id}/publish`, {});
  }
  gradeHistory(id: string): Observable<{ student: string; oldScore: number | null; newScore: number | null; changedAt: string; reason: string | null }[]> {
    return this.http.get<{ student: string; oldScore: number | null; newScore: number | null; changedAt: string; reason: string | null }[]>(`${this.base}/assessments/${id}/history`);
  }
  sessions(sectionId: string): Observable<ClassSessionRow[]> {
    return this.http.get<ClassSessionRow[]>(`${this.base}/sections/${sectionId}/sessions`);
  }
  openSession(sectionId: string, date: string, topic?: string): Observable<{ id: string }> {
    return this.http.post<{ id: string }>(`${this.base}/sections/${sectionId}/sessions`, { date, topic: topic || null });
  }
  attendance(sessionId: string): Observable<AttendanceSheet> {
    return this.http.get<AttendanceSheet>(`${this.base}/sessions/${sessionId}/attendance`);
  }
  saveAttendance(sessionId: string, records: { enrollmentId: string; status: AttendanceStatus }[]): Observable<{ recorded: number }> {
    return this.http.put<{ recorded: number }>(`${this.base}/sessions/${sessionId}/attendance`, { records });
  }
  meetings(sectionId: string): Observable<MeetingRow[]> {
    return this.http.get<MeetingRow[]>(`${this.base}/sections/${sectionId}/meetings`);
  }
  createMeeting(sectionId: string, body: { title: string; description?: string | null; startsAt: string; durationMinutes: number; mode: string; location?: string | null; joinUrl?: string | null }): Observable<MeetingRow> {
    return this.http.post<MeetingRow>(`${this.base}/sections/${sectionId}/meetings`, body);
  }
  /** A UniHub video room that starts now and is announced to the group. */
  startMeetingNow(sectionId: string): Observable<MeetingRow> {
    return this.http.post<MeetingRow>(`${this.base}/sections/${sectionId}/meetings/now`, {});
  }
  cancelMeeting(id: string): Observable<MeetingRow> {
    return this.http.post<MeetingRow>(`${this.base}/meetings/${id}/cancel`, {});
  }
  teachingDashboard(): Observable<TeachingDashboard> {
    return this.http.get<TeachingDashboard>(`${this.base}/teaching/dashboard`);
  }

  // Coursework
  activities(sectionId: string): Observable<ActivityView[]> {
    return this.http.get<ActivityView[]>(`${this.base}/sections/${sectionId}/activities`);
  }
  activity(id: string): Observable<ActivityView> {
    return this.http.get<ActivityView>(`${this.base}/activities/${id}`);
  }
  createActivity(sectionId: string, body: Record<string, unknown>): Observable<ActivityView> {
    return this.http.post<ActivityView>(`${this.base}/sections/${sectionId}/activities`, body);
  }
  updateActivity(id: string, body: Record<string, unknown>): Observable<ActivityView> {
    return this.http.patch<ActivityView>(`${this.base}/activities/${id}`, body);
  }
  deleteActivity(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/activities/${id}`);
  }
  attachFiles(id: string, files: File[]): Observable<unknown> {
    const body = new FormData();
    files.forEach((f) => body.append('files', f, f.name));
    return this.http.post(`${this.base}/activities/${id}/files`, body);
  }
  submissions(activityId: string): Observable<ActivitySubmissions> {
    return this.http.get<ActivitySubmissions>(`${this.base}/activities/${activityId}/submissions`);
  }
  submit(activityId: string, textAnswer: string, files: File[]): Observable<SubmissionView> {
    const body = new FormData();
    if (textAnswer) body.set('textAnswer', textAnswer);
    files.forEach((f) => body.append('files', f, f.name));
    return this.http.post<SubmissionView>(`${this.base}/activities/${activityId}/submission`, body);
  }
  review(submissionId: string, score: number | null, feedback: string): Observable<SubmissionView> {
    return this.http.patch<SubmissionView>(`${this.base}/submissions/${submissionId}`, { score, feedback });
  }
  fileUrl(id: string): string {
    return `${this.base}/files/${id}`;
  }

  // The student's space
  studentSchedule(periodId?: string): Observable<StudentSchedule> {
    return this.http.get<StudentSchedule>(`${this.base}/me/schedule`, { params: periodId ? { periodId } : {} });
  }
  studentDashboard(): Observable<StudentDashboard> {
    return this.http.get<StudentDashboard>(`${this.base}/me/student/dashboard`);
  }
  course(sectionId: string): Observable<CourseSpace> {
    return this.http.get<CourseSpace>(`${this.base}/me/courses/${sectionId}`);
  }
  history(): Observable<HistoryPeriod[]> {
    return this.http.get<HistoryPeriod[]>(`${this.base}/me/history`);
  }
  grades(periodId?: string): Observable<GradeReport> {
    return this.http.get<GradeReport>(`${this.base}/me/grades`, { params: periodId ? { periodId } : {} });
  }
  progress(): Observable<ProgressMap> {
    return this.http.get<ProgressMap>(`${this.base}/me/progress`);
  }

  // Ratings
  pendingRatings(): Observable<PendingRating[]> {
    return this.http.get<PendingRating[]>(`${this.base}/ratings/pending`);
  }
  rate(professorId: string, periodId: string, stars: number): Observable<void> {
    return this.http.post<void>(`${this.base}/ratings`, { professorId, periodId, stars });
  }
  professorRatings(id: string): Observable<ProfessorRatings> {
    return this.http.get<ProfessorRatings>(`${this.base}/ratings/professors/${id}`);
  }

  // Reports
  studentReport(id: string, period: string): Observable<StudentReport> {
    return this.http.get<StudentReport>(`${this.base}/reports/students/${id}`, { params: this.params({ period }) });
  }
  professorsReport(period: string, filters: Params = {}): Observable<ProfessorRow[]> {
    return this.http.get<ProfessorRow[]>(`${this.base}/reports/professors`, { params: this.params({ period, ...filters }) });
  }
  professorReport(id: string, period: string): Observable<ProfessorReport> {
    return this.http.get<ProfessorReport>(`${this.base}/reports/professors/${id}`, { params: this.params({ period }) });
  }
  programInsights(id: string, period: string): Observable<ProgramInsights> {
    return this.http.get<ProgramInsights>(`${this.base}/reports/programs/${id}/insights`, { params: this.params({ period }) });
  }
  facultyDirectors(id: string): Observable<DirectorRow[]> {
    return this.http.get<DirectorRow[]>(`${this.base}/reports/faculties/${id}/directors`);
  }
  alerts(period: string, filters: Params = {}): Observable<AlertsPage> {
    return this.http.get<AlertsPage>(`${this.base}/alerts`, { params: this.params({ period, ...filters }) });
  }

  // Communication
  contacts(q: string): Observable<Contact[]> {
    return this.http.get<Contact[]>(`${this.base}/contacts`, { params: this.params({ q }) });
  }
  conversations(): Observable<ConversationSummary[]> {
    return this.http.get<ConversationSummary[]>(`${this.base}/conversations`);
  }
  startConversation(userId: string): Observable<ConversationSummary> {
    return this.http.post<ConversationSummary>(`${this.base}/conversations`, { userId });
  }
  sectionConversation(sectionId: string): Observable<ConversationSummary> {
    return this.http.get<ConversationSummary>(`${this.base}/sections/${sectionId}/conversation`);
  }
  messages(id: string, before?: string): Observable<{ conversation: ConversationSummary; messages: ChatMessage[]; hasMore: boolean }> {
    return this.http.get<{ conversation: ConversationSummary; messages: ChatMessage[]; hasMore: boolean }>(
      `${this.base}/conversations/${id}/messages`, { params: this.params({ before }) },
    );
  }
  send(id: string, body: string): Observable<ChatMessage> {
    return this.http.post<ChatMessage>(`${this.base}/conversations/${id}/messages`, { body });
  }
  markRead(id: string): Observable<void> {
    return this.http.post<void>(`${this.base}/conversations/${id}/read`, {});
  }
  notifications(): Observable<NotificationFeed> {
    return this.http.get<NotificationFeed>(`${this.base}/notifications`);
  }
  readNotifications(ids?: string[]): Observable<void> {
    return this.http.post<void>(`${this.base}/notifications/read`, { ids: ids ?? null });
  }
  announce(title: string, body: string, facultyId?: string | null): Observable<{ recipients: number }> {
    return this.http.post<{ recipients: number }>(`${this.base}/announcements`, { title, body, facultyId: facultyId ?? null });
  }
  meetingRoom(id: string): Observable<RoomInfo> {
    return this.http.get<RoomInfo>(`${this.base}/meetings/${id}`);
  }
  /** Public (no session): what the invitation link opens, shaped like a room so the same screen can show it. */
  guestRoom(token: string): Observable<RoomInfo> {
    return this.http
      .get<Pick<RoomInfo, 'title' | 'subject' | 'hostName' | 'canJoin' | 'reason' | 'opensAt' | 'closesAt'>>(`${this.base}/guest/rooms/${encodeURIComponent(token)}`)
      .pipe(
        map((g) => ({
          ...g, id: '', sectionId: '', description: null, startsAt: '', durationMinutes: 0, mode: 'integrada' as const,
          location: null, joinUrl: null, status: 'programada' as const, groupCode: '', role: 'guest' as const,
        })),
      );
  }
  createGuestInvite(meetingId: string): Observable<{ url: string }> {
    return this.http.post<{ url: string }>(`${this.base}/meetings/${meetingId}/invite`, {});
  }
  revokeGuestInvite(meetingId: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/meetings/${meetingId}/invite`);
  }
  liveMeetings(): Observable<LiveMeeting[]> {
    return this.http.get<LiveMeeting[]>(`${this.base}/me/live`);
  }
}
