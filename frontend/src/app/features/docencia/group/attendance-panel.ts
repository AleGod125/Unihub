import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { AttendanceSheet, AttendanceStatus } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatLongDay, localIsoDate } from '../../../shared/format/format';

const STATES: { id: AttendanceStatus; key: string }[] = [
  { id: 'presente', key: 'doc.att.present' },
  { id: 'tarde', key: 'doc.att.late' },
  { id: 'justificada', key: 'doc.att.excused' },
  { id: 'ausente', key: 'doc.att.absent' },
];

/** Attendance per class session: one tap per student, everyone present in one press. */
@Component({
  selector: 'app-attendance-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './attendance-panel.html',
  styleUrl: './attendance-panel.scss',
})
export class AttendancePanel {
  private readonly api = inject(AcademicApi);
  readonly sectionId = input.required<string>();
  readonly periodEndsOn = input<string>('');

  protected readonly sessions = rxResource({ params: () => this.sectionId(), stream: ({ params }) => this.api.sessions(params) });
  protected readonly sheet = signal<AttendanceSheet | null>(null);
  protected readonly marks = signal<Record<string, AttendanceStatus>>({});
  protected readonly saving = signal(false);
  protected readonly message = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);
  protected newDate = localIsoDate();

  protected readonly states = STATES;
  protected readonly shortKey = (key: string): string => translate(`${key}.key`);
  protected readonly longDay = formatLongDay;
  protected readonly dirty = computed(() => {
    const s = this.sheet();
    if (!s) return 0;
    return s.students.filter((st) => this.marks()[st.enrollmentId] && this.marks()[st.enrollmentId] !== st.status).length;
  });
  protected readonly counts = computed(() => {
    const c: Record<string, number> = { presente: 0, tarde: 0, justificada: 0, ausente: 0 };
    for (const v of Object.values(this.marks())) c[v]++;
    return c;
  });
  protected readonly unmarked = computed(() => (this.sheet()?.students.length ?? 0) - Object.keys(this.marks()).length);

  protected open(id: string): void {
    this.message.set(null);
    this.error.set(null);
    this.api.attendance(id).subscribe({
      next: (sheet) => {
        this.sheet.set(sheet);
        this.marks.set(Object.fromEntries(sheet.students.filter((s) => s.status).map((s) => [s.enrollmentId, s.status!])));
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected openDate(): void {
    this.error.set(null);
    this.api.openSession(this.sectionId(), this.newDate).subscribe({
      next: ({ id }) => {
        this.sessions.reload();
        this.open(id);
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected mark(enrollmentId: string, status: AttendanceStatus): void {
    this.marks.update((m) => ({ ...m, [enrollmentId]: status }));
  }

  protected allPresent(): void {
    const s = this.sheet();
    if (!s) return;
    this.marks.update((m) => ({ ...Object.fromEntries(s.students.map((st) => [st.enrollmentId, 'presente' as AttendanceStatus])), ...this.onlyNonPresent(m) }));
  }

  /** "Everyone present" keeps the absences and late arrivals already marked. */
  private onlyNonPresent(m: Record<string, AttendanceStatus>): Record<string, AttendanceStatus> {
    return Object.fromEntries(Object.entries(m).filter(([, v]) => v !== 'presente'));
  }

  protected onKey(event: KeyboardEvent, enrollmentId: string, index: number): void {
    const key = event.key.toLowerCase();
    const state = STATES.find((s) => this.shortKey(s.key).toLowerCase() === key);
    if (state) {
      event.preventDefault();
      this.mark(enrollmentId, state.id);
      (document.querySelector(`[data-row="${index + 1}"]`) as HTMLElement | null)?.focus();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      (document.querySelector(`[data-row="${index + (event.key === 'ArrowDown' ? 1 : -1)}"]`) as HTMLElement | null)?.focus();
    }
  }

  protected save(): void {
    const s = this.sheet();
    if (!s) return;
    const records = Object.entries(this.marks()).map(([enrollmentId, status]) => ({ enrollmentId, status }));
    this.saving.set(true);
    this.api.saveAttendance(s.id, records).subscribe({
      next: ({ recorded }) => {
        this.saving.set(false);
        this.message.set(translate('doc.att.saved', { count: recorded }));
        this.sessions.reload();
        this.open(s.id);
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }
}
