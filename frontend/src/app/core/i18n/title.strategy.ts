import { Injectable, effect, inject } from '@angular/core';
import { Title } from '@angular/platform-browser';
import { RouterStateSnapshot, TitleStrategy } from '@angular/router';
import { MESSAGES } from './messages';
import { appLang, translate } from './i18n';

/** Route titles are written in Spanish; this shows them in the chosen language and updates when it changes. */
@Injectable({ providedIn: 'root' })
export class UniHubTitleStrategy extends TitleStrategy {
  private readonly title = inject(Title);
  private raw: string | undefined;

  constructor() {
    super();
    effect(() => {
      appLang();
      this.apply();
    });
  }

  override updateTitle(snapshot: RouterStateSnapshot): void {
    this.raw = this.buildTitle(snapshot);
    this.apply();
  }

  private apply(): void {
    if (this.raw === undefined) return;
    this.title.setTitle(MESSAGES.es[this.raw] !== undefined ? translate(this.raw) : this.raw);
  }
}
