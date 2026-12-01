import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { ActivityView } from '../../core/api/academic.models';
import { apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatBytes, formatDateTime, formatDue, formatGrade } from '../../shared/format/format';

const KIND: Record<string, string> = { tarea: 'est.kind.tarea', proyecto: 'est.kind.proyecto', material: 'est.kind.material' };

/** One activity on its own page: what is asked, the files, and the student's hand-in. */
@Component({
  selector: 'app-activity-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './activity-page.html',
  styleUrl: './activity-page.scss',
})
export class ActivityPage {
  private readonly api = inject(AcademicApi);
  readonly id = input.required<string>();
  readonly activityId = input.required<string>();

  protected readonly data = rxResource({ params: () => this.id(), stream: ({ params }) => this.api.course(params) });
  protected readonly activity = computed<ActivityView | null>(() => this.data.value()?.activities.find((a) => a.id === this.activityId()) ?? null);

  protected readonly answer = signal<string | null>(null);
  protected files: File[] = [];
  protected readonly sending = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly sent = signal(false);

  protected readonly kind = KIND;
  protected readonly grade = formatGrade;
  protected readonly due = formatDue;
  protected readonly when = formatDateTime;
  protected readonly size = formatBytes;

  /** The textarea starts from the earlier answer until the student types. */
  protected text(a: ActivityView): string {
    return this.answer() ?? a.mySubmission?.textAnswer ?? '';
  }

  protected late(a: ActivityView): boolean {
    return !!a.dueAt && new Date(a.dueAt).getTime() < Date.now();
  }

  protected fileUrl(id: string): string {
    return this.api.fileUrl(id);
  }

  protected pick(event: Event): void {
    this.files = Array.from((event.target as HTMLInputElement).files ?? []);
  }

  protected submit(a: ActivityView): void {
    if (!this.text(a).trim() && !this.files.length) {
      this.error.set(translate('est.cs.needAnswer'));
      return;
    }
    this.sending.set(true);
    this.error.set(null);
    this.api.submit(a.id, this.text(a), this.files).subscribe({
      next: () => {
        this.sending.set(false);
        this.sent.set(true);
        this.files = [];
        this.answer.set(null);
        this.data.reload();
      },
      error: (err) => {
        this.sending.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }
}
