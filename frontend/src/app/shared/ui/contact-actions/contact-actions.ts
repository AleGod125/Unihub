import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { ContactService } from '../../../core/workspace/contact';

/**
 * Quick icon actions next to whoever is responsible for something — the dean of a faculty, the
 * director of a program, the professor of a group — so starting a conversation (or asking for a
 * call) doesn't need a trip through the Mensajes page first. Renders nothing without a userId:
 * self-views (a dean looking at their own faculty) pass none and get no buttons.
 */
@Component({
  selector: 'app-contact-actions',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  template: `
    @if (userId()) {
      <span class="contact-actions">
        <button type="button" class="icon-btn" [attr.aria-label]="'ui.messageTo' | t: { name: name() || ('ui.thisPerson' | t) }" [title]="'ui.messageTo' | t: { name: name() || ('ui.thisPerson' | t) }" (click)="contact.write(userId(), base())">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path d="M2.5 4a1.5 1.5 0 0 1 1.5-1.5h8A1.5 1.5 0 0 1 13.5 4v5.5A1.5 1.5 0 0 1 12 11H6.5l-3 2.5V11H4A1.5 1.5 0 0 1 2.5 9.5V4Z" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linejoin="round" />
          </svg>
        </button>
        <button type="button" class="icon-btn" [attr.aria-label]="'ui.proposeCall' | t: { name: name() || ('ui.thisPerson' | t) }" [title]="'ui.proposeCall' | t: { name: name() || ('ui.thisPerson' | t) }" (click)="contact.call(userId(), base())">
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path
              d="M4.8 2.6c.4-.3.9-.2 1.2.1l1.1 1.3c.3.3.3.8.1 1.1l-.6.9c.5 1 1.3 1.8 2.3 2.3l.9-.6c.3-.2.8-.2 1.1.1l1.3 1.1c.3.3.4.8.1 1.2l-.8 1c-.3.4-.8.6-1.3.5-3.6-.7-6.4-3.5-7.1-7.1-.1-.5.1-1 .5-1.3Z"
              fill="currentColor"
            />
          </svg>
        </button>
      </span>
    }
  `,
  styles: `
    .contact-actions {
      display: inline-flex;
      gap: 0.125rem;
      vertical-align: middle;
    }
  `,
})
export class ContactActions {
  protected readonly contact = inject(ContactService);
  readonly userId = input<string | null | undefined>(null);
  readonly base = input.required<string>();
  readonly name = input<string | null | undefined>(null);
}
