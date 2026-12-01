import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AcademicApi } from '../api/academic-api.service';
import { apiMessage } from '../auth/auth.service';
import { translate } from '../i18n/i18n';

/** "Llamar" opens the conversation with a call-request draft (key `ui.callDraft`) ready to send: the
 * fast path for a call is still a message, and either side pastes a real meeting link. */
/** Opens (or reuses) a private conversation and goes to it, inside the current workspace. */
@Injectable({ providedIn: 'root' })
export class ContactService {
  private readonly api = inject(AcademicApi);
  private readonly router = inject(Router);
  readonly error = signal<string | null>(null);

  write(userId: string | null | undefined, base: string): void {
    if (!userId) return;
    this.error.set(null);
    this.api.startConversation(userId).subscribe({
      next: (c) => this.router.navigate([base, 'mensajes'], { queryParams: { c: c.id } }),
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  /** Same channel as `write`, but opens with a call-request draft ready to send. */
  call(userId: string | null | undefined, base: string): void {
    if (!userId) return;
    this.error.set(null);
    this.api.startConversation(userId).subscribe({
      next: (c) => this.router.navigate([base, 'mensajes'], { queryParams: { c: c.id, draft: translate('ui.callDraft') } }),
      error: (err) => this.error.set(apiMessage(err)),
    });
  }
}
