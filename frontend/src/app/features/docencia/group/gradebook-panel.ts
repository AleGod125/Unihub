import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { AssessmentRow } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatDate, formatDateTime, formatGrade } from '../../../shared/format/format';

/**
 * The gradebook: students down, assessments across. One column is edited at a
 * time; changing a score that already existed asks for a reason and leaves an
 * audit trail. Students only see a column once it is published.
 */
@Component({
  selector: 'app-gradebook-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe],
  templateUrl: './gradebook-panel.html',
  styleUrl: './gradebook-panel.scss',
})
export class GradebookPanel {
  private readonly api = inject(AcademicApi);
  readonly sectionId = input.required<string>();
  protected readonly book = rxResource({ params: () => this.sectionId(), stream: ({ params }) => this.api.gradebook(params) });

  protected readonly editing = signal<string | null>(null);
  protected readonly values = signal<Record<string, string>>({});
  protected readonly reason = signal('');
  protected readonly saving = signal(false);
  protected readonly message = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);

  protected readonly adding = signal(false);
  protected newName = '';
  protected newWeight = 20;
  protected newDue = '';
  protected readonly history = signal<{ id: string; rows: { student: string; oldScore: number | null; newScore: number | null; changedAt: string; reason: string | null }[] } | null>(null);

  protected readonly editingName = computed(() => this.book.value()?.assessments.find((a) => a.id === this.editing())?.name ?? '');
  protected readonly remaining = computed(() => 100 - (this.book.value()?.totalWeight ?? 0));
  protected readonly changedExisting = computed(() => {
    const id = this.editing();
    const b = this.book.value();
    if (!id || !b) return false;
    return Object.entries(this.values()).some(([eid, v]) => {
      const before = b.scores[eid]?.[id];
      return before !== undefined && v.trim() !== '' && Number(v.replace(',', '.')) !== before;
    });
  });
  protected readonly invalid = computed(() =>
    Object.values(this.values()).some((v) => v.trim() !== '' && !(Number(v.replace(',', '.')) >= 0 && Number(v.replace(',', '.')) <= 5)),
  );

  protected readonly grade = formatGrade;
  protected readonly date = formatDate;
  protected readonly when = formatDateTime;

  protected score(eid: string, aid: string): number | undefined {
    return this.book.value()?.scores[eid]?.[aid];
  }

  protected startEdit(a: AssessmentRow): void {
    const b = this.book.value()!;
    const values: Record<string, string> = {};
    for (const s of b.students) {
      const v = b.scores[s.enrollmentId]?.[a.id];
      values[s.enrollmentId] = v === undefined ? '' : String(v);
    }
    this.values.set(values);
    this.reason.set('');
    this.message.set(null);
    this.error.set(null);
    this.editing.set(a.id);
  }

  protected setValue(eid: string, value: string): void {
    this.values.update((v) => ({ ...v, [eid]: value }));
  }

  protected onCellKey(event: KeyboardEvent, index: number): void {
    if (event.key !== 'Enter' && event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const next = index + (event.key === 'ArrowUp' ? -1 : 1);
    (document.querySelector(`[data-cell="${next}"]`) as HTMLInputElement | null)?.focus();
  }

  protected save(): void {
    const id = this.editing();
    const b = this.book.value();
    if (!id || !b || this.invalid()) return;
    if (this.changedExisting() && this.reason().trim().length < 3) {
      this.error.set(translate('doc.gb.errReason'));
      return;
    }
    const grades = b.students
      .map((s) => {
        const raw = (this.values()[s.enrollmentId] ?? '').trim();
        const before = b.scores[s.enrollmentId]?.[id];
        const score = raw === '' ? null : Math.round(Number(raw.replace(',', '.')) * 100) / 100;
        return { enrollmentId: s.enrollmentId, score, before };
      })
      .filter((g) => g.score !== (g.before ?? null))
      .map(({ enrollmentId, score }) => ({ enrollmentId, score }));
    if (!grades.length) {
      this.editing.set(null);
      return;
    }
    this.saving.set(true);
    this.api.saveGrades(id, grades, this.reason()).subscribe({
      next: ({ changed }) => {
        this.saving.set(false);
        this.editing.set(null);
        this.message.set(translate('doc.gb.saved', { count: changed }) + '.');
        this.book.reload();
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected publish(a: AssessmentRow): void {
    this.api.publishAssessment(a.id).subscribe({
      next: () => {
        this.message.set(translate('doc.gb.assessmentPublished', { name: a.name }));
        this.book.reload();
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected addAssessment(): void {
    if (this.newName.trim().length < 2) {
      this.error.set(translate('doc.gb.errName'));
      return;
    }
    this.api.createAssessment(this.sectionId(), { name: this.newName.trim(), weight: Number(this.newWeight), dueOn: this.newDue || null }).subscribe({
      next: () => {
        this.adding.set(false);
        this.newName = '';
        this.error.set(null);
        this.book.reload();
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected showHistory(a: AssessmentRow): void {
    if (this.history()?.id === a.id) {
      this.history.set(null);
      return;
    }
    this.api.gradeHistory(a.id).subscribe((rows) => this.history.set({ id: a.id, rows }));
  }
}
