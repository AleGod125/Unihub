import { DOCUMENT } from '@angular/common';
import { Injectable, computed, effect, inject, signal } from '@angular/core';

export type ThemePreference = 'dark' | 'light' | 'system';
export type TextSize = 'normal' | 'large';

const THEME_KEY = 'unihub.theme';
const TEXT_KEY = 'unihub.textSize';

function read<T extends string>(key: string, allowed: readonly T[], fallback: T): T {
  try {
    const value = localStorage.getItem(key);
    return allowed.includes(value as T) ? (value as T) : fallback;
  } catch {
    return fallback;
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* private mode: the choice lasts until the tab closes */
  }
}

/** Theme and text size. index.html applies the saved values before first paint; this keeps them in sync afterwards. */
@Injectable({ providedIn: 'root' })
export class ThemeService {
  private readonly doc = inject(DOCUMENT);
  readonly preference = signal<ThemePreference>(read(THEME_KEY, ['dark', 'light', 'system'] as const, 'dark'));
  readonly textSize = signal<TextSize>(read(TEXT_KEY, ['normal', 'large'] as const, 'normal'));
  private readonly systemLight = signal(false);
  // Screens designed dark (the public site, the video room) hold the theme dark while they are on screen.
  private readonly darkHolds = signal(0);

  readonly effective = computed<'dark' | 'light'>(() => {
    if (this.darkHolds() > 0) return 'dark';
    const preference = this.preference();
    return preference === 'system' ? (this.systemLight() ? 'light' : 'dark') : preference;
  });

  constructor() {
    // jsdom (unit tests) has no matchMedia
    const query = typeof matchMedia === 'function' ? matchMedia('(prefers-color-scheme: light)') : null;
    if (query) {
      this.systemLight.set(query.matches);
      query.addEventListener('change', (event) => this.systemLight.set(event.matches));
    }

    effect(() => {
      const theme = this.effective();
      const root = this.doc.documentElement;
      root.dataset['theme'] = theme;
      this.doc.querySelector('meta[name="theme-color"]')?.setAttribute('content', theme === 'light' ? '#f3f4f7' : '#0b0f17');
    });
    effect(() => {
      const size = this.textSize();
      if (size === 'large') this.doc.documentElement.dataset['textSize'] = 'large';
      else delete this.doc.documentElement.dataset['textSize'];
    });
  }

  setPreference(preference: ThemePreference): void {
    this.preference.set(preference);
    write(THEME_KEY, preference);
  }

  setTextSize(size: TextSize): void {
    this.textSize.set(size);
    write(TEXT_KEY, size);
  }

  /** Keeps the theme dark until the returned function is called. */
  holdDark(): () => void {
    this.darkHolds.update((n) => n + 1);
    return () => this.darkHolds.update((n) => n - 1);
  }
}
