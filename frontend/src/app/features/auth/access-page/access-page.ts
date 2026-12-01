import { ChangeDetectionStrategy, Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService, apiCode, apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { Me, ROLE_HOME } from '../../../core/auth/auth.models';
import { BrandMark } from '../../../shared/ui/brand-mark/brand-mark';

type Step = 'email' | 'activate' | 'password';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const MIN_PASSWORD = 10;

/**
 * Sign-in: the email decides the next step. A pending account (first sign-in)
 * chooses its password with the activation code UniHub issued; an active one
 * enters its password. Domain and all rules are enforced by the API.
 */
@Component({
  selector: 'app-access-page',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, RouterLink, BrandMark, TranslatePipe],
  templateUrl: './access-page.html',
  styleUrl: './access-page.scss',
})
export class AccessPage {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);
  private readonly emailInput = viewChild<ElementRef<HTMLInputElement>>('emailInput');

  protected readonly step = signal<Step>('email');
  protected readonly busy = signal(false);
  /** Client-side messages keep their key so they follow a language change; API messages stay as sent. */
  private readonly failure = signal<{ key: string; params?: Record<string, string | number> } | { text: string } | null>(null);
  protected readonly error = computed(() => {
    const f = this.failure();
    return !f ? null : 'text' in f ? f.text : translate(f.key, f.params);
  });
  protected readonly shaking = signal(false);
  protected readonly codeRequired = signal(true);

  protected email = '';
  protected password = '';
  protected confirm = '';
  protected code = '';

  protected readonly title = computed(() =>
    translate(this.step() === 'activate' ? 'pub.access.titleActivate' : this.step() === 'password' ? 'pub.access.titlePassword' : 'pub.access.titleEmail'),
  );

  protected submitEmail(): void {
    const email = this.email.trim().toLowerCase();
    if (!EMAIL_PATTERN.test(email)) {
      this.fail('pub.access.errEmail');
      return;
    }
    this.email = email;
    this.run(this.auth.identify(email), (result) => {
      this.failure.set(null);
      if (result.next === 'activate') {
        this.codeRequired.set(result.activationCodeRequired);
        this.step.set('activate');
      } else {
        this.step.set('password');
      }
      this.focusFirstField();
    });
  }

  protected submitPassword(): void {
    if (!this.password) {
      this.fail('pub.access.errPassword');
      return;
    }
    this.run(this.auth.login(this.email, this.password), (me) => this.enter(me));
  }

  protected submitActivation(): void {
    if (this.codeRequired() && this.code.replace(/[^a-z0-9]/gi, '').length !== 8) {
      this.fail('pub.access.errCode');
      return;
    }
    if (this.password.length < MIN_PASSWORD || !/[a-záéíóúñ]/i.test(this.password) || !/\d/.test(this.password)) {
      this.fail('pub.access.errWeak', { min: MIN_PASSWORD });
      return;
    }
    if (this.password !== this.confirm) {
      this.fail('pub.access.errMatch');
      return;
    }
    this.run(this.auth.activate(this.email, this.password, this.codeRequired() ? this.code : null), (me) => this.enter(me));
  }

  protected back(): void {
    this.step.set('email');
    this.password = '';
    this.confirm = '';
    this.code = '';
    this.failure.set(null);
    setTimeout(() => this.emailInput()?.nativeElement.focus());
  }

  private enter(me: Me): void {
    this.router.navigateByUrl(me.primaryRole ? ROLE_HOME[me.primaryRole] : '/');
  }

  private run<T>(request: import('rxjs').Observable<T>, onSuccess: (value: T) => void): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.failure.set(null);
    request.subscribe({
      next: (value) => {
        this.busy.set(false);
        onSuccess(value);
      },
      error: (err) => {
        this.busy.set(false);
        this.fail(null, undefined, apiMessage(err));
        if (apiCode(err) === 'invalid_credentials') this.password = '';
      },
    });
  }

  private fail(key: string | null, params?: Record<string, string | number>, text = ''): void {
    this.failure.set(key ? { key, params } : { text });
    this.shaking.set(false);
    requestAnimationFrame(() => {
      this.shaking.set(true);
      setTimeout(() => this.shaking.set(false), 400);
    });
  }

  private focusFirstField(): void {
    setTimeout(() => document.querySelector<HTMLInputElement>('.card input:not([readonly])')?.focus());
  }
}
