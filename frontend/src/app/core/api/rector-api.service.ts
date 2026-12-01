import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../config/api.config';
import {
  ChargePage,
  Curriculum,
  DeanCandidate,
  DirectorCandidate,
  FacultyOverview,
  FacultySummary,
  FinanceOverview,
  ImportPreview,
  ImportResult,
  ImportSession,
  Overview,
  PersonRef,
  ProfessorHireRequest,
  ProfessorHireResult,
  ProfessorPerformance,
  ProgramOverview,
  ProgramSummary,
  StudentPage,
  SubjectOverview,
  TuitionValue,
  UnitLeader,
} from './rector.models';

type Params = Record<string, string | number | null | undefined>;

/** Typed client for the institutional endpoints the rector uses. */
@Injectable({ providedIn: 'root' })
export class RectorApi {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  private params(values: Params): HttpParams {
    let params = new HttpParams();
    for (const [key, value] of Object.entries(values)) {
      if (value !== null && value !== undefined && value !== '') params = params.set(key, String(value));
    }
    return params;
  }

  overview(period: string): Observable<Overview> {
    return this.http.get<Overview>(`${this.base}/metrics/overview`, { params: this.params({ period }) });
  }

  facultyOverview(id: string, period: string): Observable<FacultyOverview> {
    return this.http.get<FacultyOverview>(`${this.base}/metrics/faculties/${id}`, { params: this.params({ period }) });
  }

  programOverview(id: string, period: string): Observable<ProgramOverview> {
    return this.http.get<ProgramOverview>(`${this.base}/metrics/programs/${id}`, { params: this.params({ period }) });
  }

  faculties(period: string): Observable<FacultySummary[]> {
    return this.http.get<FacultySummary[]>(`${this.base}/faculties`, { params: this.params({ period }) });
  }

  createFaculty(name: string): Observable<FacultySummary> {
    return this.http.post<FacultySummary>(`${this.base}/faculties`, { name });
  }

  updateFaculty(id: string, changes: { name?: string; code?: string; isActive?: boolean }): Observable<FacultySummary> {
    return this.http.patch<FacultySummary>(`${this.base}/faculties/${id}`, changes);
  }

  deleteFaculty(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/faculties/${id}`);
  }

  deanCandidates(facultyId: string): Observable<DeanCandidate[]> {
    return this.http.get<DeanCandidate[]>(`${this.base}/faculties/${facultyId}/dean-candidates`);
  }

  assignDean(facultyId: string, professorId: string): Observable<{ dean: PersonRef }> {
    return this.http.put<{ dean: PersonRef }>(`${this.base}/faculties/${facultyId}/dean`, { professorId });
  }

  directorCandidates(programId: string): Observable<DirectorCandidate[]> {
    return this.http.get<DirectorCandidate[]>(`${this.base}/programs/${programId}/director-candidates`);
  }

  assignDirector(programId: string, professorId: string): Observable<{ director: PersonRef }> {
    return this.http.put<{ director: PersonRef }>(`${this.base}/programs/${programId}/director`, { professorId });
  }

  programs(period: string, facultyId?: string | null): Observable<ProgramSummary[]> {
    return this.http.get<ProgramSummary[]>(`${this.base}/programs`, { params: this.params({ period, facultyId }) });
  }

  createProgram(
    facultyId: string,
    input: { name: string; durationSemesters: number; level?: string; modality?: string; shift?: string },
  ): Observable<ProgramSummary> {
    return this.http.post<ProgramSummary>(`${this.base}/faculties/${facultyId}/programs`, input);
  }

  deleteProgram(id: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/programs/${id}`);
  }

  curriculum(programId: string): Observable<Curriculum> {
    return this.http.get<Curriculum>(`${this.base}/programs/${programId}/curriculum`);
  }

  subjectOverview(programId: string, subjectId: string, period: string): Observable<SubjectOverview> {
    return this.http.get<SubjectOverview>(`${this.base}/programs/${programId}/curriculum/${subjectId}/overview`, { params: this.params({ period }) });
  }

  addToCurriculum(programId: string, entry: { level: number; name: string; credits: number; isRequired: boolean }): Observable<Curriculum> {
    return this.http.post<Curriculum>(`${this.base}/programs/${programId}/curriculum`, entry);
  }

  removeFromCurriculum(programId: string, entryId: string): Observable<Curriculum> {
    return this.http.delete<Curriculum>(`${this.base}/programs/${programId}/curriculum/${entryId}`);
  }

  deans(period: string): Observable<UnitLeader[]> {
    return this.http.get<UnitLeader[]>(`${this.base}/performance/deans`, { params: this.params({ period }) });
  }

  directors(period: string): Observable<UnitLeader[]> {
    return this.http.get<UnitLeader[]>(`${this.base}/performance/directors`, { params: this.params({ period }) });
  }

  professors(period: string): Observable<ProfessorPerformance[]> {
    return this.http.get<ProfessorPerformance[]>(`${this.base}/performance/professors`, { params: this.params({ period }) });
  }

  finance(period: string): Observable<FinanceOverview> {
    return this.http.get<FinanceOverview>(`${this.base}/finance/overview`, { params: this.params({ period }) });
  }

  getTuition(programId: string, period: string): Observable<TuitionValue> {
    return this.http.get<TuitionValue>(`${this.base}/finance/programs/${programId}/tuition`, { params: this.params({ period }) });
  }

  setTuition(programId: string, period: string, amount: number): Observable<TuitionValue> {
    return this.http.put<TuitionValue>(
      `${this.base}/finance/programs/${programId}/tuition`,
      { amount },
      { params: this.params({ period }) },
    );
  }

  students(filters: Params): Observable<StudentPage> {
    return this.http.get<StudentPage>(`${this.base}/students`, { params: this.params(filters) });
  }

  hireProfessor(body: ProfessorHireRequest): Observable<ProfessorHireResult> {
    return this.http.post<ProfessorHireResult>(`${this.base}/people/professors`, body);
  }

  deactivatePerson(userId: string): Observable<{ userId: string; status: string }> {
    return this.http.post<{ userId: string; status: string }>(`${this.base}/people/${userId}/deactivate`, {});
  }

  charges(filters: Params): Observable<ChargePage> {
    return this.http.get<ChargePage>(`${this.base}/finance/charges`, { params: this.params(filters) });
  }

  createImportSession(entityType: string): Observable<ImportSession> {
    return this.http.post<ImportSession>(`${this.base}/bulk-import/sessions`, { entityType });
  }

  uploadImportChunk(sessionId: string, index: number, total: number, chunk: Blob): Observable<{ received: number }> {
    const body = new FormData();
    body.set('chunk', chunk, 'chunk');
    body.set('index', String(index));
    body.set('total', String(total));
    return this.http.post<{ received: number }>(`${this.base}/bulk-import/sessions/${sessionId}/chunks`, body);
  }

  receivedImportChunks(sessionId: string): Observable<{ received: number[]; totalChunks: number | null }> {
    return this.http.get<{ received: number[]; totalChunks: number | null }>(
      `${this.base}/bulk-import/sessions/${sessionId}/chunks`,
    );
  }

  finalizeImport(sessionId: string, filename: string): Observable<ImportPreview> {
    return this.http.post<ImportPreview>(`${this.base}/bulk-import/sessions/${sessionId}/finalize`, { filename });
  }

  commitImport(sessionId: string, mapping: Record<string, string>): Observable<ImportResult> {
    return this.http.post<ImportResult>(`${this.base}/bulk-import/sessions/${sessionId}/commit`, { mapping });
  }

  discardImport(sessionId: string): Observable<void> {
    return this.http.delete<void>(`${this.base}/bulk-import/sessions/${sessionId}`);
  }
}
