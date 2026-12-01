import { ChangeDetectionStrategy, Component, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { SubmissionView } from '../../core/api/academic.models';
import { apiMessage } from '../../core/auth/auth.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatBytes, formatDateTime, formatDue, formatGrade } from '../../shared/format/format';

/** Who handed in what, and a quick review loop: open, read, grade, comment, next. */
@Component({
  selector: 'app-activity-review',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './activity-review.html',
})
export class ActivityReview {
  private readonly api = inject(AcademicApi);
  readonly id = input.required<string>();
  protected readonly data = rxResource({ params: () => this.id(), stream: ({ params }) => this.api.submissions(params) });
  protected readonly open = signal<string | null>(null);
  protected readonly score = signal('');
  protected readonly feedback = signal('');
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly filter = signal<'todos' | 'pendientes' | 'sin-entrega'>('todos');

  protected readonly when = formatDateTime;
  protected readonly due = formatDue;
  protected readonly grade = formatGrade;
  protected readonly size = formatBytes;

  protected fileUrl(id: string): string {
    return this.api.fileUrl(id);
  }

  protected visible(sub: SubmissionView | null): boolean {
    const f = this.filter();
    return f === 'todos' || (f === 'pendientes' && sub?.status === 'entregada') || (f === 'sin-entrega' && !sub);
  }

  protected review(sub: SubmissionView): void {
    this.open.set(this.open() === sub.id ? null : sub.id);
    this.score.set(sub.score !== null ? String(sub.score) : '');
    this.feedback.set(sub.feedback ?? '');
    this.error.set(null);
  }

  protected save(sub: SubmissionView): void {
    const raw = this.score().trim().replace(',', '.');
    this.saving.set(true);
    this.api.review(sub.id, raw === '' ? null : Number(raw), this.feedback()).subscribe({
      next: () => {
        this.saving.set(false);
        this.open.set(null);
        this.data.reload();
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }
}
