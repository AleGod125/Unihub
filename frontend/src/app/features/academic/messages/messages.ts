import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { ActivatedRoute } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { Subject, debounceTime, switchMap } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { ChatMessage, Contact, ConversationSummary } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatDateTime, formatTime } from '../../../shared/format/format';

/** Translation keys for the role names shown under a contact (Dirección is the short form here). */
const ROLE_NAMES: Record<string, string> = {
  rector: 'role.rector',
  decano: 'role.decano',
  director: 'acad.role.director',
  profesor: 'role.profesor',
  estudiante: 'role.estudiante',
};

/** Two panes: conversations on the left, the open thread on the right. Polls while visible. */
@Component({
  selector: 'app-messages',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe],
  templateUrl: './messages.html',
  styleUrl: './messages.scss',
})
export class Messages {
  private readonly api = inject(AcademicApi);
  private readonly route = inject(ActivatedRoute);
  private readonly thread = viewChild<ElementRef<HTMLElement>>('thread');
  private readonly composer = viewChild<ElementRef<HTMLTextAreaElement>>('composer');

  protected readonly conversations = signal<ConversationSummary[] | null>(null);
  protected readonly activeId = signal<string | null>(null);
  protected readonly active = computed(() => this.conversations()?.find((c) => c.id === this.activeId()) ?? null);
  protected readonly messages = signal<ChatMessage[]>([]);
  protected readonly loadingThread = signal(false);
  protected readonly draft = signal('');
  protected readonly sending = signal(false);
  protected readonly error = signal<string | null>(null);

  protected readonly searching = signal(false);
  protected readonly query = signal('');
  protected readonly contacts = signal<Contact[]>([]);
  private readonly search$ = new Subject<string>();

  protected readonly time = formatTime;
  protected readonly when = formatDateTime;

  constructor() {
    this.loadList();
    const startWith = this.route.snapshot.queryParamMap.get('c');
    // "Proponer una llamada" lands here with the conversation open and this draft ready to edit and send.
    const draft = this.route.snapshot.queryParamMap.get('draft');
    if (draft) this.draft.set(draft);
    if (startWith) this.open(startWith, !!draft);
    this.search$
      .pipe(
        debounceTime(220),
        switchMap((q) => this.api.contacts(q)),
        takeUntilDestroyed(),
      )
      .subscribe({ next: (c) => this.contacts.set(c), error: () => this.contacts.set([]) });
    const timer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      this.loadList();
      if (this.activeId()) this.refreshThread();
    }, 8000);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  private loadList(): void {
    this.api.conversations().subscribe({ next: (c) => this.conversations.set(c), error: () => this.conversations.set([]) });
  }

  protected open(id: string, focusComposer = false): void {
    this.activeId.set(id);
    this.searching.set(false);
    this.loadingThread.set(true);
    this.error.set(null);
    this.api.messages(id).subscribe({
      next: (r) => {
        this.messages.set(r.messages);
        this.loadingThread.set(false);
        this.api.markRead(id).subscribe(() => this.loadList());
        this.scrollDown();
        if (focusComposer) this.focusComposer();
      },
      error: (err) => {
        this.loadingThread.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }

  /** Puts the cursor at the end of the pre-filled draft, ready to send or edit. */
  private focusComposer(): void {
    requestAnimationFrame(() => {
      const el = this.composer()?.nativeElement;
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });
  }

  private refreshThread(): void {
    const id = this.activeId()!;
    this.api.messages(id).subscribe((r) => {
      if (r.messages.length !== this.messages().length) {
        this.messages.set(r.messages);
        this.api.markRead(id).subscribe();
        this.scrollDown();
      }
    });
  }

  private scrollDown(): void {
    requestAnimationFrame(() => {
      const el = this.thread()?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    });
  }

  protected onSearch(value: string): void {
    this.query.set(value);
    if (value.trim().length >= 2) this.search$.next(value.trim());
    else this.contacts.set([]);
  }

  protected startWith(contact: Contact): void {
    this.api.startConversation(contact.userId).subscribe({
      next: (c) => {
        this.query.set('');
        this.contacts.set([]);
        this.loadList();
        this.open(c.id);
      },
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected send(): void {
    const body = this.draft().trim();
    const id = this.activeId();
    if (!body || !id || this.sending()) return;
    this.sending.set(true);
    this.api.send(id, body).subscribe({
      next: (m) => {
        this.messages.update((list) => [...list, m]);
        this.draft.set('');
        this.sending.set(false);
        this.loadList();
        this.scrollDown();
      },
      error: (err) => {
        this.sending.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      this.send();
    }
  }

  protected roleLine(roles: string[]): string {
    return roles.map((r) => (ROLE_NAMES[r] ? translate(ROLE_NAMES[r]) : r)).join(' · ');
  }

  protected initials(name: string): string {
    return name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  }

  /** A new day starts a new group of messages. */
  protected showDay(i: number): boolean {
    const list = this.messages();
    return i === 0 || list[i].createdAt.slice(0, 10) !== list[i - 1].createdAt.slice(0, 10);
  }
}
