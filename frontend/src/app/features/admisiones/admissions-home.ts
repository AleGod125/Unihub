import { ChangeDetectionStrategy, Component, inject, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AdmissionsApi } from '../../core/api/admissions.api';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatDateTime, formatInt } from '../../shared/format/format';

const PER_PAGE = 10;

/** Admisiones' home: how many people were admitted and the latest records, searchable. */
@Component({
  selector: 'app-admissions-home',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './admissions-home.html',
  styleUrl: './admissions-home.scss',
})
export class AdmissionsHome {
  private readonly api = inject(AdmissionsApi);
  protected readonly query = signal('');
  protected readonly page = signal(1);
  protected readonly data = rxResource({
    params: () => ({ q: this.query(), page: this.page() }),
    stream: ({ params }) => this.api.list(params.q, params.page, PER_PAGE),
  });
  protected readonly int = formatInt;
  protected readonly when = formatDateTime;
  protected readonly perPage = PER_PAGE;

  protected search(value: string): void {
    this.query.set(value.trim());
    this.page.set(1);
  }

  protected pages(total: number): number {
    return Math.max(1, Math.ceil(total / PER_PAGE));
  }
}
