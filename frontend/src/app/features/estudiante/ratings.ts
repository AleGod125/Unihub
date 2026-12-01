import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../core/api/academic-api.service';
import { PendingRating } from '../../core/api/academic.models';
import { apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';

/** Rate the professors of a finished period, anonymously. */
@Component({
  selector: 'app-ratings',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './ratings.html',
  styleUrl: './ratings.scss',
})
export class Ratings {
  private readonly api = inject(AcademicApi);
  protected readonly pending = rxResource({ stream: () => this.api.pendingRatings() });
  protected readonly stars = signal<Record<string, number>>({});
  protected readonly hover = signal<Record<string, number>>({});
  protected readonly sent = signal<string[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly busy = signal<string | null>(null);
  protected readonly labels = ['', 'est.rt.l1', 'est.rt.l2', 'est.rt.l3', 'est.rt.l4', 'est.rt.l5'];

  protected starLabel(n: number): string {
    return `${translate('est.rt.star', { count: n })}: ${translate(this.labels[n])}`;
  }

  protected key(p: PendingRating): string {
    return `${p.professor.id}-${p.period.id}`;
  }

  protected preview(p: PendingRating, value: number): void {
    this.hover.set({ [this.key(p)]: value });
  }

  protected set(p: PendingRating, value: number): void {
    this.stars.update((s) => ({ ...s, [this.key(p)]: value }));
  }

  protected onKey(event: KeyboardEvent, p: PendingRating): void {
    const current = this.stars()[this.key(p)] ?? 0;
    if (event.key === 'ArrowRight' || event.key === 'ArrowUp') {
      event.preventDefault();
      this.set(p, Math.min(5, current + 1));
    } else if (event.key === 'ArrowLeft' || event.key === 'ArrowDown') {
      event.preventDefault();
      this.set(p, Math.max(1, current - 1));
    }
  }

  protected submit(p: PendingRating): void {
    const value = this.stars()[this.key(p)];
    if (!value || !p.professor.id) return;
    this.busy.set(this.key(p));
    this.error.set(null);
    this.api.rate(p.professor.id, p.period.id, value).subscribe({
      next: () => {
        this.busy.set(null);
        this.sent.update((s) => [...s, this.key(p)]);
      },
      error: (err) => {
        this.busy.set(null);
        this.error.set(apiMessage(err));
      },
    });
  }
}
