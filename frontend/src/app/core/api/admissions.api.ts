import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { API_BASE_URL } from '../config/api.config';

export type DocumentType = 'CC' | 'TI' | 'CE' | 'PA';
export type PhotoKind = 'front' | 'back' | 'face';

export interface MailResult {
  status: 'sent' | 'failed' | 'not_configured' | 'no_address';
  to: string | null;
}

export interface AdmissionOptions {
  period: { id: string; code: string };
  programs: { id: string; name: string; level: string }[];
  /** Demo switch from the server: the photos may be skipped. */
  allowSkipPhotos: boolean;
}

export interface Admission {
  id: string;
  name: string;
  givenNames: string;
  firstSurname: string;
  secondSurname: string | null;
  documentType: DocumentType;
  documentNumber: string;
  phone: string;
  contactEmail: string;
  program: { id: string; name: string };
  period: { id: string; code: string };
  institutionalEmail: string;
  studentCode: string;
  status: 'admitido';
  photos: Record<PhotoKind, boolean>;
  createdAt: string;
}

export interface CreatedAdmission extends Admission {
  /** Shown once: Admisiones hands it to the new student. */
  activationCode: string;
  email: MailResult;
}

export interface AdmissionsPage {
  total: number;
  today: number;
  periodCode: string;
  periodTotal: number;
  page: number;
  perPage: number;
  items: Admission[];
}

@Injectable({ providedIn: 'root' })
export class AdmissionsApi {
  private readonly http = inject(HttpClient);
  private readonly base = `${inject(API_BASE_URL)}/admissions`;

  options(): Observable<AdmissionOptions> {
    return this.http.get<AdmissionOptions>(`${this.base}/options`);
  }
  create(body: FormData): Observable<CreatedAdmission> {
    return this.http.post<CreatedAdmission>(this.base, body);
  }
  list(q: string, page: number, perPage: number): Observable<AdmissionsPage> {
    let params = new HttpParams().set('page', page).set('perPage', perPage);
    if (q) params = params.set('q', q);
    return this.http.get<AdmissionsPage>(this.base, { params });
  }
  get(id: string): Observable<Admission> {
    return this.http.get<Admission>(`${this.base}/${id}`);
  }
  /** The session cookie authorises the <img> request; the API serves it with no-store. */
  photoUrl(id: string, kind: PhotoKind): string {
    return `${this.base}/${id}/files/${kind}`;
  }
}
