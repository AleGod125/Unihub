import { ChangeDetectionStrategy, Component, DestroyRef, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, Router } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { RoomInfo } from '../../core/api/academic.models';
import { API_BASE_URL } from '../../core/config/api.config';
import { ROLE_HOME } from '../../core/auth/auth.models';
import { AuthService } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { ThemeService } from '../../core/theme/theme.service';
import { LocalMedia } from './local-media';
import { Notice, Participant, RoomSession } from './room-session';
import { StreamDirective } from './stream.directive';

type Phase = 'loading' | 'blocked' | 'lobby' | 'room';
type Blocked = 'not_open_yet' | 'ended' | 'cancelled' | 'forbidden' | 'missing';

/** UniHub's own video room: lobby, then a WebRTC mesh signalled by the API. Always dark. */
@Component({
  selector: 'app-room',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe, StreamDirective],
  templateUrl: './room.html',
  styleUrl: './room.scss',
  host: { '(document:keydown)': 'shortcut($event)' },
})
export class Room {
  private readonly api = inject(AcademicApi);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly base = inject(API_BASE_URL);
  private readonly auth = inject(AuthService);
  private readonly id = this.route.snapshot.paramMap.get('id') ?? '';
  /** Set when the page was opened from an invitation link: no account, the link is the credential. */
  private readonly guestToken = this.route.snapshot.paramMap.get('token');
  protected readonly isGuest = this.guestToken !== null;
  protected readonly guestName = signal('');
  protected readonly nameMissing = signal(false);
  protected get name(): string {
    return this.isGuest ? this.guestName().trim() : (this.auth.me()?.user.name ?? '');
  }

  protected readonly phase = signal<Phase>('loading');
  protected readonly blocked = signal<Blocked>('missing');
  protected readonly info = signal<RoomInfo | null>(null);
  protected readonly media = new LocalMedia();
  protected session: RoomSession | null = null;

  protected readonly chatOpen = signal(false);
  protected readonly unread = signal(0);
  protected readonly confirmEnd = signal(false);
  protected readonly inviteOpen = signal(false);
  protected readonly inviteUrl = signal<string | null>(null);
  protected readonly inviteBusy = signal(false);
  protected readonly inviteError = signal(false);
  protected readonly inviteCopied = signal(false);
  protected readonly announcement = signal('');
  protected readonly canShare = typeof navigator.mediaDevices?.getDisplayMedia === 'function';
  protected readonly isHost = computed(() => this.info()?.role === 'host');
  protected readonly opensAt = computed(() => {
    const at = this.info()?.opensAt;
    return at ? new Date(at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';
  });

  constructor() {
    const release = inject(ThemeService).holdDark();
    inject(DestroyRef).onDestroy(() => {
      release();
      this.session?.leave();
      this.media.stopAll();
    });
    const info$ = this.guestToken !== null ? this.api.guestRoom(this.guestToken) : this.api.meetingRoom(this.id);
    info$.subscribe({
      next: (info) => {
        this.info.set(info);
        if (!info.canJoin) return this.block((info.reason ?? 'ended') as Blocked);
        this.phase.set('lobby');
        void this.media.start().then(() => this.media.setMic(info.role === 'host' && this.media.micOn()));
      },
      error: (e) => this.block(e.status === 403 ? 'forbidden' : 'missing'),
    });
  }

  private block(reason: Blocked): void {
    this.blocked.set(reason);
    this.phase.set('blocked');
  }

  protected enter(): void {
    if (this.isGuest && this.name.length < 2) {
      this.nameMissing.set(true);
      return;
    }
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    const path = this.guestToken !== null
      ? `/rooms/guest/${encodeURIComponent(this.guestToken)}/ws?name=${encodeURIComponent(this.name)}`
      : `/rooms/${this.id}/ws`;
    const session = new RoomSession(`${proto}//${location.host}${this.base}${path}`, this.media);
    session.onNotice = (kind, who) => this.announce(kind, who);
    session.onChat = (line) => {
      if (!line.mine && !this.chatOpen()) this.unread.update((n) => n + 1);
    };
    this.session = session;
    this.phase.set('room');
    session.connect();
  }

  /** Rejoin after a lost connection or a full room. */
  protected retry(): void {
    this.session?.leave();
    this.enter();
  }

  private announce(kind: Notice, who: string): void {
    const key = kind === 'joined' ? 'sala.joined' : kind === 'left' ? 'sala.left' : 'sala.handRaised';
    this.announcement.set(translate(key, { name: who }));
  }

  protected tiles(): Participant[] {
    return this.session?.peers() ?? [];
  }

  protected cols(): number {
    const n = this.tiles().length + 1;
    return n <= 1 ? 1 : n <= 4 ? 2 : n <= 9 ? 3 : 4;
  }

  protected initials(name: string): string {
    return name.split(' ').filter(Boolean).slice(0, 2).map((w) => w[0]).join('').toUpperCase();
  }

  protected toggleChat(): void {
    this.chatOpen.update((v) => !v);
    if (this.chatOpen()) this.unread.set(0);
  }

  protected send(input: HTMLInputElement): void {
    this.session?.sendChat(input.value);
    input.value = '';
  }

  /** Host: opens the invitation panel, creating the link the first time (the same link is returned afterwards). */
  protected toggleInvite(): void {
    if (this.inviteOpen()) {
      this.inviteOpen.set(false);
      return;
    }
    this.inviteOpen.set(true);
    this.inviteCopied.set(false);
    if (this.inviteUrl()) return;
    this.inviteBusy.set(true);
    this.inviteError.set(false);
    this.api.createGuestInvite(this.id).subscribe({
      next: ({ url }) => {
        this.inviteBusy.set(false);
        this.inviteUrl.set(url);
        void this.copyInvite();
      },
      error: () => {
        this.inviteBusy.set(false);
        this.inviteError.set(true);
      },
    });
  }

  protected async copyInvite(input?: HTMLInputElement): Promise<void> {
    const url = this.inviteUrl();
    if (!url) return;
    try {
      await navigator.clipboard.writeText(url);
      this.inviteCopied.set(true);
    } catch {
      input?.select();
    }
  }

  protected revokeInvite(): void {
    this.api.revokeGuestInvite(this.id).subscribe(() => {
      this.inviteUrl.set(null);
      this.inviteOpen.set(false);
    });
  }

  protected async toggleShare(): Promise<void> {
    if (this.media.sharing()) this.media.stopShare();
    else await this.media.startShare();
  }

  /** The host hanging up ends the class for everyone, not just for them — nobody should be left
   * waiting in a room with no professor. */
  protected leave(): void {
    if (this.isHost()) this.session?.end();
    else this.session?.leave();
    this.media.stopAll();
    this.back();
  }

  protected back(): void {
    if (history.length > 1) return history.back();
    const role = this.auth.me()?.primaryRole;
    void this.router.navigateByUrl(role ? ROLE_HOME[role] : '/');
  }

  protected shortcut(event: KeyboardEvent): void {
    const target = event.target as HTMLElement;
    if (event.ctrlKey || event.metaKey || event.altKey || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return;
    if (this.phase() === 'loading' || this.phase() === 'blocked') return;
    const key = event.key.toLowerCase();
    if (key === 'm') void this.media.setMic(!this.media.micOn());
    else if (key === 'v') void this.media.setCam(!this.media.camOn());
  }
}
