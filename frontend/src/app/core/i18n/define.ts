export type Lang = 'es' | 'en';
/** A message, or [singular, plural] chosen by params.count. */
export type Msg = string | readonly [string, string];
export type Params = Record<string, string | number>;

/** Both languages must define the same keys (the compiler checks it). */
export interface Messages<K extends string = string> {
  es: Record<K, Msg>;
  en: Record<K, Msg>;
}
export const defineMessages = <K extends string>(messages: Messages<K>): Messages<K> => messages;
