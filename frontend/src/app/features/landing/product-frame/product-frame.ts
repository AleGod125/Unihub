import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  afterNextRender,
  computed,
  inject,
  signal,
} from '@angular/core';
import { InView } from '../../../shared/motion/in-view.directive';
import { BrandMark } from '../../../shared/ui/brand-mark/brand-mark';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { MODULES, ModuleId } from '../landing.content';

type View = Extract<ModuleId, 'home' | 'schedule' | 'tasks' | 'notices' | 'meetings'>;

/** Modules the demo walks through, with the view each one shows. */
const TOUR: View[] = ['home', 'schedule', 'tasks', 'notices', 'meetings'];

const STEP_MS = 3400;

/**
 * Illustrative, self-running product frame. It shows UniHub's structure
 * (modules and view shapes) with skeletons only: no invented data.
 */
@Component({
  selector: 'app-product-frame',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [BrandMark, InView, TranslatePipe],
  templateUrl: './product-frame.html',
  styleUrl: './product-frame.scss',
})
export class ProductFrame {
  protected readonly modules = MODULES;
  protected readonly weekDays = ['pub.day.mon', 'pub.day.tue', 'pub.day.wed', 'pub.day.thu', 'pub.day.fri'];
  protected readonly slots = Array.from({ length: 15 }, (_, i) => i);

  private readonly step = signal(0);
  /** Replays the title's entrance on every step. */
  protected readonly swapping = signal(false);
  private visible = false;
  private hovered = false;
  private timer = 0;

  protected readonly current = computed(() => TOUR[this.step()]);
  protected readonly currentLabel = computed(() => MODULES.find((m) => m.id === this.current())!.label);
  protected readonly activeIndex = computed(() => MODULES.findIndex((m) => m.id === this.current()));

  constructor() {
    const destroyRef = inject(DestroyRef);
    afterNextRender(() => {
      if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
      this.timer = window.setInterval(() => {
        if (this.visible && !this.hovered && !document.hidden) {
          this.step.update((s) => (s + 1) % TOUR.length);
          this.swapping.set(false);
          requestAnimationFrame(() => this.swapping.set(true));
        }
      }, STEP_MS);
      destroyRef.onDestroy(() => clearInterval(this.timer));
    });
  }

  protected onVisible(visible: boolean): void {
    this.visible = visible;
  }

  protected setHover(hovered: boolean): void {
    this.hovered = hovered;
  }
}
