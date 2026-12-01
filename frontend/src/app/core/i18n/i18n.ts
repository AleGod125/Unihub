import { Injectable, computed, isDevMode, signal } from '@angular/core';
import { Lang, Params } from './define';
import { MESSAGES } from './messages';

export { defineMessages } from './define';
export type { Lang, Messages, Msg, Params } from './define';

const LANG_KEY = 'unihub.lang';

function initialLang(): Lang {
  try {
    return localStorage.getItem(LANG_KEY) === 'en' ? 'en' : 'es';
  } catch {
    return 'es';
  }
}

/** The language in use. Reading it inside a template, computed or effect makes that code update on change. */
export const appLang = signal<Lang>(initialLang());
/** BCP-47 tag for Intl formatters. */
export const localeTag = computed(() => (appLang() === 'en' ? 'en-US' : 'es-CO'));

export function translate(key: string, params?: Params): string {
  if (!key) return '';
  const lang = appLang();
  const raw = MESSAGES[lang][key] ?? MESSAGES.es[key];
  if (raw === undefined) {
    if (isDevMode()) console.warn(`[i18n] falta la clave: ${key}`);
    return key;
  }
  const text = typeof raw === 'string' ? raw : Number(params?.['count']) === 1 ? raw[0] : raw[1];
  return params ? text.replace(/\{(\w+)\}/g, (_, name: string) => String(params[name] ?? `{${name}}`)) : text;
}

@Injectable({ providedIn: 'root' })
export class I18n {
  readonly lang = appLang.asReadonly();
  readonly t = translate;

  setLang(lang: Lang): void {
    appLang.set(lang);
    try {
      localStorage.setItem(LANG_KEY, lang);
    } catch {
      /* private mode: the choice lasts until the tab closes */
    }
    document.documentElement.lang = lang === 'en' ? 'en' : 'es-CO';
  }
}
