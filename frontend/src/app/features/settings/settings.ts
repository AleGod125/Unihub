import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { I18n, Lang } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { TextSize, ThemePreference, ThemeService } from '../../core/theme/theme.service';

@Component({
  selector: 'app-settings',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './settings.html',
  styleUrl: './settings.scss',
})
export class Settings {
  protected readonly i18n = inject(I18n);
  protected readonly theme = inject(ThemeService);

  protected readonly languages: { id: Lang; name: string }[] = [
    { id: 'es', name: 'Español' },
    { id: 'en', name: 'English' },
  ];
  protected readonly themes: ThemePreference[] = ['dark', 'light', 'system'];
  protected readonly sizes: TextSize[] = ['normal', 'large'];
}
