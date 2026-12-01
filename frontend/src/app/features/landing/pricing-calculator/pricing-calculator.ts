import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  computed,
  effect,
  inject,
  signal,
  untracked,
} from '@angular/core';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { InView } from '../../../shared/motion/in-view.directive';
import {
  CostEstimate,
  MAX_STUDENTS,
  PRICE_PER_STUDENT_SEMESTER,
  clampStudents,
  estimateCost,
  formatCop,
  formatCount,
} from './pricing';

const DEFAULT_STUDENTS = 5_000;
const STEP = 100;
const SLIDER_MAX = 50_000;
const PRESETS = [1_000, 5_000, 10_000, 25_000];

const easeOutCubic = (t: number) => 1 - Math.pow(1 - t, 3);

/** Interactive cost estimate for UniHub Standard. */
@Component({
  selector: 'app-pricing-calculator',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [InView, TranslatePipe],
  templateUrl: './pricing-calculator.html',
  styleUrl: './pricing-calculator.scss',
})
export class PricingCalculator {
  protected readonly price = computed(() => formatCop(PRICE_PER_STUDENT_SEMESTER));
  protected readonly presets = PRESETS;
  protected readonly sliderMax = SLIDER_MAX;
  protected readonly step = STEP;
  protected readonly includes = ['pub.plan.i0', 'pub.plan.i1', 'pub.plan.i2'];

  protected readonly students = signal(DEFAULT_STUDENTS);
  /** What the number field shows; raw digits while typing, grouped otherwise. */
  private readonly typed = signal<string | null>(null);
  protected readonly inputText = computed(() => this.typed() ?? formatCount(this.students()));
  protected readonly estimate = computed(() => estimateCost(this.students()));
  /** Tweened values shown on screen. */
  protected readonly shown = signal<CostEstimate>({ monthly: 0, semester: 0, annual: 0 });
  /** Replays the highlight on the semester figure after each change. */
  protected readonly ticking = signal(false);
  protected readonly summary = signal('');

  protected readonly fill = computed(() => Math.min(this.students(), SLIDER_MAX) / SLIDER_MAX);
  protected readonly formula = computed(() =>
    translate('pub.calc.formula', {
      price: this.price(),
      students: formatCount(this.students()),
      total: formatCop(this.estimate().semester),
    }),
  );
  protected readonly valueText = computed(() => translate('pub.calc.valueText', { count: this.inputText() }));

  protected readonly formatCop = formatCop;
  protected readonly formatCount = formatCount;

  private started = false;
  private frame = 0;
  private summaryTimer = 0;
  private readonly reduced =
    typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;

  constructor() {
    effect(() => {
      const target = this.estimate();
      untracked(() => {
        if (!this.started) return;
        this.animateTo(target, 480);
        this.tick();
        this.announce(target);
      });
    });

    inject(DestroyRef).onDestroy(() => {
      cancelAnimationFrame(this.frame);
      clearTimeout(this.summaryTimer);
    });
  }

  /** The figures count up from zero the first time the calculator is seen. */
  protected onVisible(visible: boolean): void {
    if (!visible || this.started) return;
    this.started = true;
    this.animateTo(this.estimate(), 1100);
    this.announce(this.estimate());
  }

  protected onType(event: Event): void {
    const raw = (event.target as HTMLInputElement).value.replace(/\D/g, '').slice(0, 7);
    this.typed.set(raw);
    this.students.set(clampStudents(Number(raw || 0)));
  }

  protected onBlur(): void {
    this.typed.set(null);
  }

  protected onFocus(event: FocusEvent): void {
    const input = event.target as HTMLInputElement;
    this.typed.set(String(this.students()));
    requestAnimationFrame(() => input.select());
  }

  protected onKey(event: KeyboardEvent): void {
    if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      this.nudge(event.key === 'ArrowUp' ? STEP : -STEP, false);
      this.typed.set(String(this.students()));
    }
  }

  protected onSlide(event: Event): void {
    this.set(Number((event.target as HTMLInputElement).value));
  }

  protected nudge(delta: number, format = true): void {
    const next = clampStudents(Math.round((this.students() + delta) / STEP) * STEP);
    this.students.set(next);
    if (format) this.typed.set(null);
  }

  protected set(value: number): void {
    const next = clampStudents(value);
    this.students.set(next);
    this.typed.set(null);
  }

  protected atMax(): boolean {
    return this.students() >= MAX_STUDENTS;
  }

  private animateTo(target: CostEstimate, duration: number): void {
    cancelAnimationFrame(this.frame);
    if (this.reduced) {
      this.shown.set(target);
      return;
    }
    const from = this.shown();
    const start = performance.now();
    const step = (now: number) => {
      const t = easeOutCubic(Math.min(1, (now - start) / duration));
      this.shown.set({
        monthly: from.monthly + (target.monthly - from.monthly) * t,
        semester: from.semester + (target.semester - from.semester) * t,
        annual: from.annual + (target.annual - from.annual) * t,
      });
      if (t < 1) this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }

  private tick(): void {
    this.ticking.set(false);
    requestAnimationFrame(() => this.ticking.set(true));
  }

  /** Screen readers hear the settled totals, not every intermediate frame. */
  private announce(target: CostEstimate): void {
    clearTimeout(this.summaryTimer);
    this.summaryTimer = window.setTimeout(() => {
      this.summary.set(
        translate('pub.calc.summary', {
          students: formatCount(this.students()),
          monthly: formatCop(target.monthly),
          semester: formatCop(target.semester),
          annual: formatCop(target.annual),
        }),
      );
    }, 700);
  }
}
