import { Pipe, PipeTransform } from '@angular/core';
import { Params, translate } from './i18n';

/** {{ 'nav.home' | t }} · {{ 'courses.count' | t: { count: n } }}. Impure on purpose: it reads the language signal. */
@Pipe({ name: 't', pure: false })
export class TranslatePipe implements PipeTransform {
  transform(key: string, params?: Params): string {
    return translate(key, params);
  }
}
