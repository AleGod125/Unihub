import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AdmissionsApi, CreatedAdmission, DocumentType } from '../../core/api/admissions.api';
import { apiCode, apiMessage } from '../../core/auth/auth.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { CameraCapture } from '../../shared/ui/camera-capture/camera-capture';

interface Model {
  fullName: string;
  documentType: DocumentType;
  documentNumber: string;
  phone: string;
  contactEmail: string;
  programId: string;
}

const EMPTY: Model = {
  fullName: '', documentType: 'CC', documentNumber: '', phone: '', contactEmail: '', programId: '',
};
// Field → message key of its error; the same rules the API enforces.
const STEP_FIELDS: (keyof Model)[][] = [
  ['fullName', 'documentNumber', 'phone', 'contactEmail', 'programId'],
  [],
  [],
  [],
];
const STEPS = ['adm.step.data', 'adm.step.document', 'adm.step.face', 'adm.step.review'];

/**
 * Splits one "full name" input into the three parts the API still expects, by the common
 * Spanish-name convention: the last word is the second surname, the one before it the first
 * surname, everything else is given names. Two words → no second surname. One word → given
 * names only, left for validation to flag (a surname is required).
 */
function splitFullName(full: string): { givenNames: string; firstSurname: string; secondSurname: string } {
  const words = full.trim().split(/\s+/).filter(Boolean);
  if (words.length <= 1) return { givenNames: words.join(' '), firstSurname: '', secondSurname: '' };
  if (words.length === 2) return { givenNames: words[0], firstSurname: words[1], secondSurname: '' };
  return { givenNames: words.slice(0, -2).join(' '), firstSurname: words[words.length - 2], secondSurname: words[words.length - 1] };
}

/** Four steps: personal data, document photos, face photo, review. Nothing is saved until the last one. */
@Component({
  selector: 'app-new-admission',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, RouterLink, TranslatePipe, CameraCapture],
  templateUrl: './new-admission.html',
  styleUrl: './new-admission.scss',
})
export class NewAdmission {
  private readonly api = inject(AdmissionsApi);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);
  protected readonly options = rxResource({ stream: () => this.api.options() });

  protected readonly steps = STEPS;
  protected readonly step = signal(0);
  protected readonly model = signal<Model>({ ...EMPTY });
  protected readonly front = signal<File | null>(null);
  protected readonly back = signal<File | null>(null);
  protected readonly face = signal<File | null>(null);
  // Demo: the person chose to skip the document or face capture (only offered when the server allows it).
  protected readonly skipDocument = signal(false);
  protected readonly skipFace = signal(false);
  protected readonly tried = signal<Set<number>>(new Set());
  protected readonly sending = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly result = signal<CreatedAdmission | null>(null);
  protected readonly copied = signal<string | null>(null);

  protected readonly thumbs = computed(() => [
    { label: 'adm.shot.front', file: this.front() },
    { label: 'adm.shot.back', file: this.back() },
    { label: 'adm.shot.face', file: this.face() },
  ]);

  private readonly previews = new Map<File, string>();

  protected readonly errors = computed<Partial<Record<keyof Model | 'front' | 'back' | 'face', string>>>(() => {
    const m = this.model();
    const e: Partial<Record<keyof Model | 'front' | 'back' | 'face', string>> = {};
    if (splitFullName(m.fullName).firstSurname === '') e.fullName = 'adm.err.fullName';
    if (!/^[A-Za-z0-9]{4,20}$/.test(m.documentNumber.replace(/[.\s]/g, ''))) e.documentNumber = 'adm.err.documentNumber';
    if (!/^\+?\d{7,15}$/.test(m.phone.replace(/[\s().-]/g, ''))) e.phone = 'adm.err.phone';
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]{2,}$/.test(m.contactEmail.trim())) e.contactEmail = 'adm.err.email';
    if (!m.programId) e.programId = 'adm.err.program';
    if (!this.front() && !this.skipDocument()) e.front = 'adm.err.front';
    if (!this.back() && !this.skipDocument()) e.back = 'adm.err.back';
    if (!this.face() && !this.skipFace()) e.face = 'adm.err.face';
    return e;
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.previews.forEach((url) => URL.revokeObjectURL(url)));
  }

  protected set<K extends keyof Model>(key: K, value: Model[K]): void {
    this.model.update((m) => ({ ...m, [key]: value }));
  }

  protected shown(field: keyof Model | 'front' | 'back' | 'face', step: number): string | null {
    return this.tried().has(step) ? (this.errors()[field] ?? null) : null;
  }

  private stepErrors(step: number): string[] {
    const e = this.errors();
    const keys: (keyof Model | 'front' | 'back' | 'face')[] =
      step === 0 ? STEP_FIELDS[0] : step === 1 ? ['front', 'back'] : step === 2 ? ['face'] : [];
    return keys.filter((k) => e[k]) as string[];
  }

  /** Demo only: moves on without this capture. */
  protected skip(kind: 'document' | 'face'): void {
    (kind === 'document' ? this.skipDocument : this.skipFace).set(true);
    this.next();
  }

  protected next(): void {
    const current = this.step();
    const bad = this.stepErrors(current);
    if (bad.length) {
      this.tried.update((s) => new Set(s).add(current));
      queueMicrotask(() => {
        const target = this.host.nativeElement.querySelector<HTMLElement>('[aria-invalid="true"], .step-error');
        target?.focus?.();
      });
      return;
    }
    this.go(current + 1);
  }

  protected go(step: number): void {
    // Only already-valid steps can be jumped to; moving forward goes through next().
    if (step > this.step() && this.stepErrors(this.step()).length) return;
    this.step.set(Math.max(0, Math.min(3, step)));
    this.error.set(null);
  }

  protected previewOf(file: File | null): string | null {
    if (!file) return null;
    let url = this.previews.get(file);
    if (!url) {
      url = URL.createObjectURL(file);
      this.previews.set(file, url);
    }
    return url;
  }

  protected programName(id: string): string {
    return this.options.value()?.programs.find((p) => p.id === id)?.name ?? '';
  }

  protected submit(): void {
    if (this.sending() || Object.keys(this.errors()).length) return;
    const m = this.model();
    const name = splitFullName(m.fullName);
    const body = new FormData();
    body.set('givenNames', name.givenNames);
    body.set('firstSurname', name.firstSurname);
    if (name.secondSurname) body.set('secondSurname', name.secondSurname);
    body.set('documentType', m.documentType);
    body.set('documentNumber', m.documentNumber);
    body.set('phone', m.phone);
    body.set('contactEmail', m.contactEmail.trim());
    body.set('programId', m.programId);
    const front = this.front();
    const back = this.back();
    const face = this.face();
    if (front) body.set('documentFront', front, 'documento-frente.jpg');
    if (back) body.set('documentBack', back, 'documento-reverso.jpg');
    if (face) body.set('face', face, 'rostro.jpg');
    if (!front || !back || !face) body.set('skipPhotos', 'true');
    this.sending.set(true);
    this.error.set(null);
    this.api.create(body).subscribe({
      next: (created) => {
        this.sending.set(false);
        this.result.set(created);
      },
      error: (err) => {
        this.sending.set(false);
        this.error.set(apiMessage(err));
        // A taken document is a data problem: take the person back to where it is typed.
        if (apiCode(err) === 'document_taken') this.step.set(0);
      },
    });
  }

  protected async copy(value: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(value);
      this.copied.set(value);
      setTimeout(() => this.copied.set(null), 2000);
    } catch {
      /* clipboard can be blocked; the value stays selectable on screen */
    }
  }

  protected another(): void {
    this.result.set(null);
    this.model.set({ ...EMPTY });
    this.front.set(null);
    this.back.set(null);
    this.face.set(null);
    this.skipDocument.set(false);
    this.skipFace.set(false);
    this.tried.set(new Set());
    this.step.set(0);
    this.error.set(null);
  }
}
