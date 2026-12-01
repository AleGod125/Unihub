import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { RectorApi } from '../../../core/api/rector-api.service';
import { IMPORT_ENTITY_TYPES, ImportField, ImportPreview, ImportResult } from '../../../core/api/rector.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

/** Each request carries one slice, never the whole file: a 100+ GB upload must not touch the browser's memory at once. */
const CHUNK_SIZE = 16 * 1024 * 1024;
/** A few slices in flight at a time keeps a huge upload from taking forever over one connection. */
const CONCURRENCY = 4;
/** Per-chunk retry delays before giving up: a flaky connection should not restart an hours-long upload. */
const RETRY_DELAYS_MS = [500, 1500, 4000];
const RESUME_KEY = 'unihub.bulkImport.resume';
const ACCEPTED_EXTENSIONS = new Set(['.csv', '.xlsx']);
const AUTO = '__auto__';
const UNUSED = '';

/** Import order: later entities reference earlier ones by name (profesores→facultad, estudiantes→programa, decanos/directores→profesor). */
const ENTITY_ORDER = ['facultades', 'programas', 'profesores', 'estudiantes', 'decanos', 'directores'];

/** A folder export names one file per entity, in Spanish or English, singular or plural. */
const FILE_NAME_MATCHES: Record<string, string> = {
  facultad: 'facultades',
  facultades: 'facultades',
  faculty: 'facultades',
  faculties: 'facultades',
  programa: 'programas',
  programas: 'programas',
  program: 'programas',
  programs: 'programas',
  profesor: 'profesores',
  profesores: 'profesores',
  professor: 'profesores',
  professors: 'profesores',
  docente: 'profesores',
  docentes: 'profesores',
  estudiante: 'estudiantes',
  estudiantes: 'estudiantes',
  student: 'estudiantes',
  students: 'estudiantes',
  alumno: 'estudiantes',
  alumnos: 'estudiantes',
  decano: 'decanos',
  decanos: 'decanos',
  dean: 'decanos',
  deans: 'decanos',
  director: 'directores',
  directores: 'directores',
  directors: 'directores',
};

type Step = 'select' | 'queue-review' | 'uploading' | 'mapping' | 'committing' | 'result' | 'batch-result';

interface ResumeRecord {
  fingerprint: string;
  sessionId: string;
  entityType: string;
}

interface QueueEntry {
  file: File;
  entityType: string;
  status: 'pending' | 'active' | 'done' | 'error';
  result?: ImportResult;
  error?: string;
}

function fileFingerprint(file: File): string {
  return `${file.name}:${file.size}:${file.lastModified}`;
}

function loadResume(): ResumeRecord | null {
  try {
    const raw = localStorage.getItem(RESUME_KEY);
    return raw ? (JSON.parse(raw) as ResumeRecord) : null;
  } catch {
    return null;
  }
}

function saveResume(record: ResumeRecord): void {
  try {
    localStorage.setItem(RESUME_KEY, JSON.stringify(record));
  } catch {
    // Best-effort convenience only: losing it just means a retry starts over.
  }
}

function clearResume(): void {
  try {
    localStorage.removeItem(RESUME_KEY);
  } catch {
    // Nothing to clean up if storage isn't available.
  }
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = bytes;
  let unitIndex = -1;
  do {
    value /= 1024;
    unitIndex++;
  } while (value >= 1024 && unitIndex < units.length - 1);
  return `${value.toFixed(value < 10 ? 1 : 0)} ${units[unitIndex]}`;
}

function isAcceptedFile(name: string): boolean {
  const dot = name.lastIndexOf('.');
  const ext = dot >= 0 ? name.slice(dot).toLowerCase() : '';
  return ACCEPTED_EXTENSIONS.has(ext);
}

function matchEntityType(filename: string): string | null {
  const dot = filename.lastIndexOf('.');
  const base = dot >= 0 ? filename.slice(0, dot) : filename;
  const plain = base
    .normalize('NFKD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[^a-z]/g, '');
  return FILE_NAME_MATCHES[plain] ?? null;
}

@Component({
  selector: 'app-bulk-import',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe],
  templateUrl: './bulk-import.html',
})
export class BulkImport {
  private readonly api = inject(RectorApi);

  protected readonly entityTypes = IMPORT_ENTITY_TYPES;
  protected readonly entityType = signal(IMPORT_ENTITY_TYPES[0].value);
  protected readonly step = signal<Step>('select');

  protected readonly fileName = signal<string | null>(null);
  protected readonly progress = signal(0);
  protected readonly uploadedBytes = signal(0);
  protected readonly totalBytes = signal(0);
  protected readonly resuming = signal(false);
  protected readonly error = signal<string | null>(null);

  protected readonly sessionId = signal<string | null>(null);
  protected readonly headers = signal<string[]>([]);
  protected readonly preview = signal<string[][]>([]);
  protected readonly fields = signal<ImportField[]>([]);
  protected readonly mapping = signal<Record<string, string>>({});

  protected readonly result = signal<ImportResult | null>(null);

  // Folder import: several files, one entity type each, processed in dependency order.
  protected readonly batchMode = signal(false);
  protected readonly queue = signal<QueueEntry[]>([]);
  protected readonly queueIndex = signal(0);
  protected readonly unmatchedFiles = signal<string[]>([]);
  private queueResume?: () => void;

  protected readonly batchTotals = computed(() => {
    const entries = this.queue();
    return {
      created: entries.reduce((sum, e) => sum + (e.result?.created ?? 0), 0),
      failed: entries.reduce((sum, e) => sum + (e.result?.failed ?? 0), 0),
      filesErrored: entries.filter((e) => e.status === 'error').length,
    };
  });

  protected readonly AUTO = AUTO;
  protected readonly UNUSED = UNUSED;
  protected readonly bytes = formatBytes;
  protected readonly entityLabel = (value: string) => (IMPORT_ENTITY_TYPES.some((t) => t.value === value) ? translate('rect.bi.entity.' + value) : value);

  protected readonly canCommit = computed(() => {
    const mapping = this.mapping();
    return this.fields().every((f) => !f.required || (mapping[f.key] && mapping[f.key] !== UNUSED));
  });

  protected selectEntityType(value: string): void {
    this.entityType.set(value);
  }

  protected async onFileChosen(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;

    if (!isAcceptedFile(file.name)) {
      this.error.set(translate('rect.bi.unsupported'));
      return;
    }

    this.error.set(null);
    this.batchMode.set(false);
    try {
      const preview = await this.uploadAndFinalize(file, this.entityType());
      this.applyPreview(preview);
      this.step.set('mapping');
    } catch (err) {
      // The resume record is kept on purpose: picking the same file again continues instead of restarting.
      this.error.set(apiMessage(err));
      this.step.set('select');
    }
  }

  protected onFolderChosen(event: Event): void {
    const input = event.target as HTMLInputElement;
    const files = Array.from(input.files ?? []);
    input.value = '';
    if (!files.length) return;

    const matched: QueueEntry[] = [];
    const unmatched: string[] = [];
    for (const file of files) {
      if (file.name.startsWith('.')) continue; // .DS_Store and the like
      const entityType = isAcceptedFile(file.name) ? matchEntityType(file.name) : null;
      if (entityType) {
        matched.push({ file, entityType, status: 'pending' });
      } else {
        unmatched.push((file as File & { webkitRelativePath?: string }).webkitRelativePath || file.name);
      }
    }
    matched.sort((a, b) => ENTITY_ORDER.indexOf(a.entityType) - ENTITY_ORDER.indexOf(b.entityType));

    if (!matched.length) {
      this.error.set(translate('rect.bi.noneRecognized'));
      return;
    }

    this.error.set(null);
    this.queue.set(matched);
    this.unmatchedFiles.set(unmatched);
    this.step.set('queue-review');
  }

  protected removeFromQueue(index: number): void {
    this.queue.update((q) => q.filter((_, i) => i !== index));
  }

  protected async runQueue(): Promise<void> {
    this.error.set(null);
    this.batchMode.set(true);
    const entries = this.queue();
    for (let i = 0; i < entries.length; i++) {
      this.queueIndex.set(i);
      this.updateQueueEntry(i, { status: 'active' });
      try {
        const preview = await this.uploadAndFinalize(entries[i].file, entries[i].entityType);
        this.applyPreview(preview);
        if (this.canCommit()) {
          await this.commit();
        } else {
          this.step.set('mapping');
          await new Promise<void>((resolve) => {
            this.queueResume = resolve;
          });
        }
      } catch (err) {
        this.updateQueueEntry(i, { status: 'error', error: apiMessage(err) });
      }
    }
    this.batchMode.set(false);
    this.step.set('batch-result');
  }

  /** Abandons the current file but keeps the batch going; used only while paused on a manual mapping step. */
  protected skipQueuedFile(): void {
    if (!this.batchMode()) return;
    this.updateQueueEntry(this.queueIndex(), { status: 'error', error: translate('rect.bi.skipped') });
    this.queueResume?.();
    this.queueResume = undefined;
  }

  private updateQueueEntry(index: number, patch: Partial<QueueEntry>): void {
    this.queue.update((q) => q.map((entry, i) => (i === index ? { ...entry, ...patch } : entry)));
  }

  private applyPreview(preview: ImportPreview): void {
    this.headers.set(preview.headers);
    this.preview.set(preview.preview);
    this.fields.set(preview.fields);
    this.mapping.set(
      Object.fromEntries(
        preview.fields.map((f) => {
          const suggested = preview.suggestedMapping[f.key];
          return [f.key, suggested ?? (f.auto ? AUTO : UNUSED)];
        }),
      ),
    );
  }

  private async uploadAndFinalize(file: File, entityType: string): Promise<ImportPreview> {
    this.fileName.set(file.name);
    this.step.set('uploading');
    this.progress.set(0);
    this.uploadedBytes.set(0);
    this.totalBytes.set(file.size);
    this.resuming.set(false);

    const fingerprint = fileFingerprint(file);
    const saved = loadResume();
    let sessionId: string;
    let alreadyReceived = new Set<number>();

    if (saved && saved.fingerprint === fingerprint && saved.entityType === entityType) {
      try {
        const status = await firstValueFrom(this.api.receivedImportChunks(saved.sessionId));
        sessionId = saved.sessionId;
        alreadyReceived = new Set(status.received);
        this.resuming.set(alreadyReceived.size > 0);
      } catch {
        sessionId = (await firstValueFrom(this.api.createImportSession(entityType))).sessionId;
      }
    } else {
      sessionId = (await firstValueFrom(this.api.createImportSession(entityType))).sessionId;
    }

    this.sessionId.set(sessionId);
    saveResume({ fingerprint, sessionId, entityType });

    await this.uploadInChunks(file, sessionId, alreadyReceived);

    const preview = await firstValueFrom(this.api.finalizeImport(sessionId, file.name));
    clearResume();
    this.resuming.set(false);
    return preview;
  }

  private async uploadInChunks(file: File, sessionId: string, alreadyReceived: Set<number>): Promise<void> {
    const total = Math.max(1, Math.ceil(file.size / CHUNK_SIZE));
    const chunkSize = (index: number) => Math.min(file.size, (index + 1) * CHUNK_SIZE) - index * CHUNK_SIZE;

    let uploadedBytes = 0;
    for (const index of alreadyReceived) uploadedBytes += chunkSize(index);
    this.uploadedBytes.set(uploadedBytes);
    this.progress.set(file.size ? Math.round((uploadedBytes / file.size) * 100) : 100);

    const pending = Array.from({ length: total }, (_, i) => i).filter((i) => !alreadyReceived.has(i));
    let cursor = 0;
    const next = (): number | null => (cursor < pending.length ? pending[cursor++] : null);

    const worker = async () => {
      for (let index = next(); index !== null; index = next()) {
        const start = index * CHUNK_SIZE;
        const chunk = file.slice(start, start + CHUNK_SIZE);
        await this.uploadChunkWithRetry(sessionId, index, total, chunk);
        uploadedBytes += chunk.size;
        this.uploadedBytes.set(uploadedBytes);
        this.progress.set(file.size ? Math.round((uploadedBytes / file.size) * 100) : 100);
      }
    };
    await Promise.all(Array.from({ length: Math.min(CONCURRENCY, Math.max(1, pending.length)) }, () => worker()));
  }

  private async uploadChunkWithRetry(sessionId: string, index: number, total: number, chunk: Blob): Promise<void> {
    for (let attempt = 0; ; attempt++) {
      try {
        await firstValueFrom(this.api.uploadImportChunk(sessionId, index, total, chunk));
        return;
      } catch (err) {
        if (attempt >= RETRY_DELAYS_MS.length) throw err;
        await new Promise((resolve) => setTimeout(resolve, RETRY_DELAYS_MS[attempt]));
      }
    }
  }

  protected setMapping(key: string, column: string): void {
    this.mapping.update((m) => ({ ...m, [key]: column }));
  }

  protected async commit(): Promise<void> {
    const sessionId = this.sessionId();
    if (!sessionId || !this.canCommit()) return;
    this.step.set('committing');
    this.error.set(null);
    try {
      const result = await firstValueFrom(this.api.commitImport(sessionId, this.mapping()));
      if (this.batchMode()) {
        this.updateQueueEntry(this.queueIndex(), { status: 'done', result });
      } else {
        this.result.set(result);
        this.step.set('result');
      }
    } catch (err) {
      if (this.batchMode()) {
        this.updateQueueEntry(this.queueIndex(), { status: 'error', error: apiMessage(err) });
      } else {
        this.error.set(apiMessage(err));
        this.step.set('mapping');
        return;
      }
    }
    this.queueResume?.();
    this.queueResume = undefined;
  }

  protected async cancel(): Promise<void> {
    const sessionId = this.sessionId();
    clearResume();
    this.queueResume = undefined;
    if (sessionId) {
      try {
        await firstValueFrom(this.api.discardImport(sessionId));
      } catch {
        // The session may already be gone; starting over is what matters.
      }
    }
    this.startOver();
  }

  protected startOver(): void {
    this.step.set('select');
    this.fileName.set(null);
    this.progress.set(0);
    this.uploadedBytes.set(0);
    this.totalBytes.set(0);
    this.resuming.set(false);
    this.error.set(null);
    this.sessionId.set(null);
    this.headers.set([]);
    this.preview.set([]);
    this.fields.set([]);
    this.mapping.set({});
    this.result.set(null);
    this.batchMode.set(false);
    this.queue.set([]);
    this.queueIndex.set(0);
    this.unmatchedFiles.set([]);
  }
}
