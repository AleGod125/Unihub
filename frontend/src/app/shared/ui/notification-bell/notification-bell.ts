import { ChangeDetectionStrategy, Component, DestroyRef, ElementRef, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { NotificationFeed } from '../../../core/api/academic.models';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';

const POLL_MS = 45_000;

/** In-app notifications: a quiet count in the top bar and a panel that opens in place. */
@Component({
  selector: 'app-notification-bell',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './notification-bell.html',
  styleUrl: './notification-bell.scss',
  host: {
    '(document:click)': 'onOutside($event)',
    '(document:keydown.escape)': 'open.set(false)',
  },
})
export class NotificationBell {
  private readonly api = inject(AcademicApi);
  private readonly router = inject(Router);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  protected readonly feed = signal<NotificationFeed | null>(null);
  protected readonly open = signal(false);
  protected readonly unread = computed(() => this.feed()?.unread ?? 0);
  protected readonly unreadLabel = computed(() => {
    const n = this.unread();
    return n === 0 ? translate('ui.notifNone') : translate('ui.notifUnread', { count: n });
  });

  constructor() {
    this.load();
    const timer = setInterval(() => {
      if (document.visibilityState === 'visible') this.load();
    }, POLL_MS);
    inject(DestroyRef).onDestroy(() => clearInterval(timer));
  }

  private load(): void {
    this.api.notifications().subscribe({ next: (f) => this.feed.set(f), error: () => undefined });
  }

  protected toggle(): void {
    this.open.update((v) => !v);
    if (this.open()) this.load();
  }

  protected onOutside(event: MouseEvent): void {
    if (this.open() && !this.host.nativeElement.contains(event.target as Node)) this.open.set(false);
  }

  protected follow(item: NotificationFeed['items'][number]): void {
    if (!item.read) this.api.readNotifications([item.id]).subscribe(() => this.load());
    this.open.set(false);
    if (item.link) this.router.navigateByUrl(item.link);
  }

  protected readAll(): void {
    this.api.readNotifications().subscribe(() => this.load());
  }

  protected ago(iso: string): string {
    const minutes = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
    if (minutes < 1) return translate('ui.agoNow');
    if (minutes < 60) return translate('ui.agoMin', { count: minutes });
    const hours = Math.round(minutes / 60);
    if (hours < 24) return translate('ui.agoHours', { count: hours });
    const days = Math.round(hours / 24);
    return days === 1 ? translate('ui.agoYesterday') : translate('ui.agoDays', { count: days });
  }
}
