import { ChangeDetectionStrategy, Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { AcademicApi } from '../../core/api/academic-api.service';
import { AuthService, apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatInt } from '../../shared/format/format';
import { FacultyDetail } from '../rectoria/faculty-detail/faculty-detail';

/** The dean's home: their faculty's own indicators (programs, directors) plus announcements —
 * the programs table already lives in FacultyDetail, shared with how the rector sees a faculty. */
@Component({
  selector: 'app-dean-home',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FacultyDetail, FormsModule, TranslatePipe],
  templateUrl: './dean-home.html',
})
export class DeanHome {
  private readonly api = inject(AcademicApi);
  private readonly auth = inject(AuthService);
  protected readonly facultyId = computed(() => this.auth.me()?.roles.find((r) => r.role === 'decano' && r.faculty)?.faculty?.id ?? null);

  protected readonly composing = signal(false);
  protected title = '';
  protected body = '';
  protected readonly sending = signal(false);
  protected readonly sent = signal<string | null>(null);
  protected readonly error = signal<string | null>(null);

  protected announce(): void {
    if (this.title.trim().length < 3 || this.body.trim().length < 3) {
      this.error.set(translate('rect.dean.needText'));
      return;
    }
    this.sending.set(true);
    this.error.set(null);
    this.api.announce(this.title, this.body, this.facultyId()).subscribe({
      next: ({ recipients }) => {
        this.sending.set(false);
        this.composing.set(false);
        this.sent.set(translate('rect.dean.sent', { count: formatInt(recipients) }));
        this.title = '';
        this.body = '';
      },
      error: (err) => {
        this.sending.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }
}
