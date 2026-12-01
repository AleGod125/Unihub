import { ViewportScroller } from '@angular/common';
import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  afterNextRender,
  effect,
  inject,
  signal,
} from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';
import { I18n, Lang, translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { Meta } from '@angular/platform-browser';
import { ThemeService } from '../../core/theme/theme.service';
import { BrandMark } from '../../shared/ui/brand-mark/brand-mark';

/** Layout for public, signed-out surfaces: sticky header and footer. */
@Component({
  selector: 'app-public-shell',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterOutlet, RouterLink, RouterLinkActive, BrandMark, TranslatePipe],
  templateUrl: './public-shell.html',
  styleUrl: './public-shell.scss',
  host: {
    '[class.is-scrolled]': 'scrolled()',
    '[class.menu-open]': 'menuOpen()',
    '(document:keydown.escape)': 'closeMenu()',
  },
})
export class PublicShell {
  // The public site is designed dark whatever theme is chosen for the workspaces.
  private readonly releaseDark = inject(ThemeService).holdDark();
  private readonly destroy = inject(DestroyRef).onDestroy(() => this.releaseDark());
  protected readonly scrolled = signal(false);
  protected readonly menuOpen = signal(false);

  protected readonly i18n = inject(I18n);
  protected readonly langs: { code: Lang; label: string; name: string }[] = [
    { code: 'es', label: 'ES', name: 'Español' },
    { code: 'en', label: 'EN', name: 'English' },
  ];

  protected readonly nav = [
    { label: 'pub.nav.platform', fragment: 'plataforma' },
    { label: 'pub.nav.roles', fragment: 'roles' },
    { label: 'pub.nav.data', fragment: 'datos' },
    { label: 'pub.nav.price', fragment: 'precio' },
  ];

  constructor() {
    const destroyRef = inject(DestroyRef);
    // Sections carry their own top padding; a small offset keeps headings clear of the sticky header.
    inject(ViewportScroller).setOffset([0, 24]);
    inject(Router)
      .events.pipe(
        filter((e) => e instanceof NavigationEnd),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.menuOpen.set(false));

    const meta = inject(Meta);
    effect(() => meta.updateTag({ name: 'description', content: translate('pub.meta.description') }));

    afterNextRender(() => {
      const onScroll = () => this.scrolled.set(window.scrollY > 8);
      window.addEventListener('scroll', onScroll, { passive: true });
      onScroll();
      destroyRef.onDestroy(() => window.removeEventListener('scroll', onScroll));
    });
  }

  protected toggleMenu(): void {
    this.menuOpen.update((open) => !open);
  }

  protected closeMenu(): void {
    this.menuOpen.set(false);
  }

  /** Skip links must not navigate: with <base href="/"> a bare #hash would leave the route. */
  protected skipToContent(event: Event): void {
    event.preventDefault();
    document.getElementById('contenido')?.focus();
  }
}
