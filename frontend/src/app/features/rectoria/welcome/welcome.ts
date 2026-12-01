import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  inject,
  signal,
  viewChild,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatGrade, formatInt, formatPct } from '../../../shared/format/format';
import { LineChart } from '../../../shared/ui/line-chart/line-chart';

/**
 * Example figures for the first-run preview. They are invented on purpose, so
 * every surface that shows them says so: a rector must never mistake them for
 * their own institution.
 */
const SAMPLE = {
  students: 4820,
  newStudents: 612,
  averageGrade: 4.12,
  desertionRate: 7.4,
  periods: ['2024-1', '2024-2', '2025-1', '2025-2', '2026-1', '2026-2'],
  enrolment: [3980, 4150, 4310, 4505, 4660, 4820],
  faculties: [
    { key: 'rect.wel.fac.eng', dean: 'Luisa Marín', students: 1740, grade: 4.05 },
    { key: 'rect.wel.fac.health', dean: 'Andrés Peña', students: 1285, grade: 4.28 },
    { key: 'rect.wel.fac.econ', dean: 'Carolina Ruiz', students: 1096, grade: 3.98 },
    { key: 'rect.wel.fac.law', dean: 'Mateo Salazar', students: 699, grade: 4.17 },
  ],
};

const STEPS = [
  { n: 1, title: 'rect.wel.step1.title', detail: 'rect.wel.step1.detail' },
  { n: 2, title: 'rect.wel.step2.title', detail: 'rect.wel.step2.detail' },
  { n: 3, title: 'rect.wel.step3.title', detail: 'rect.wel.step3.detail' },
];

const easeOutCubic = (t: number): number => 1 - (1 - t) ** 3;

@Component({
  selector: 'app-welcome',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, LineChart, TranslatePipe],
  templateUrl: './welcome.html',
  styleUrl: './welcome.scss',
})
export class Welcome {
  private readonly auth = inject(AuthService);

  protected readonly steps = STEPS;
  protected readonly sample = SAMPLE;
  protected readonly firstName = computed(() => this.auth.me()?.user.name.split(' ')[0] ?? '');
  protected readonly universityName = computed(() => this.auth.me()?.university.name ?? translate('rect.wel.yourUniversity'));

  protected readonly int = formatInt;
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;

  protected readonly enrolmentSeries = computed(() => [
    { name: translate('rect.ov.kpi.enrolled'), color: 'var(--series-1)', values: SAMPLE.enrolment as (number | null)[] },
  ]);

  /** The example figures count up once, so the preview reads as a dashboard filling in. */
  private readonly counted = signal(0);
  protected readonly shown = computed(() => {
    const t = this.counted();
    return {
      students: SAMPLE.students * t,
      newStudents: SAMPLE.newStudents * t,
      averageGrade: SAMPLE.averageGrade * t,
      desertionRate: SAMPLE.desertionRate * t,
    };
  });

  private readonly heroCta = viewChild.required<ElementRef<HTMLElement>>('heroCta');
  /** The pinned bar only takes over once the hero's own button is off screen. */
  protected readonly ctaPinned = signal(false);

  private frame = 0;

  constructor() {
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      const observer = new IntersectionObserver(([entry]) => this.ctaPinned.set(!entry.isIntersecting));
      observer.observe(this.heroCta().nativeElement);
      destroyRef.onDestroy(() => observer.disconnect());
    });

    const reduced = typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduced) {
      this.counted.set(1);
    } else {
      const duration = 900;
      const delay = 420;
      const start = performance.now() + delay;
      const step = (now: number) => {
        const t = easeOutCubic(Math.max(0, Math.min(1, (now - start) / duration)));
        this.counted.set(t);
        if (t < 1) this.frame = requestAnimationFrame(step);
      };
      this.frame = requestAnimationFrame(step);
    }
    destroyRef.onDestroy(() => cancelAnimationFrame(this.frame));
  }
}
