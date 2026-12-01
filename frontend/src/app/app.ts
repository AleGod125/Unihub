import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { RouterOutlet } from '@angular/router';
import { I18n } from './core/i18n/i18n';
import { ThemeService } from './core/theme/theme.service';

@Component({
  selector: 'app-root',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterOutlet],
  template: '<router-outlet />',
})
export class App {
  constructor() {
    // Created at start so the saved theme and language apply to every screen, signed in or not.
    inject(ThemeService);
    const lang = inject(I18n).lang();
    document.documentElement.lang = lang === 'en' ? 'en' : 'es-CO';
  }
}
