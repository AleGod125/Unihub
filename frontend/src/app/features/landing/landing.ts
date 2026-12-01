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
  viewChildren,
} from '@angular/core';
import { RouterLink } from '@angular/router';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { InView } from '../../shared/motion/in-view.directive';
import {
  INDICATORS,
  MODULES,
  ModuleId,
  PILLARS,
  ROLES,
  Role,
  STRUCTURE,
  STUDENT_QUESTIONS,
  TODAY_SYSTEMS,
} from './landing.content';
import { PricingCalculator } from './pricing-calculator/pricing-calculator';
import { ProductFrame } from './product-frame/product-frame';

/** Where each module floats before it docks (percent of the frame stage). */
const SCATTER: Record<ModuleId, { x: number; y: number }> = {
  home: { x: 3, y: -9 },
  schedule: { x: 22, y: -14 },
  courses: { x: 74, y: -11 },
  tasks: { x: 86, y: 14 },
  grades: { x: -2, y: 26 },
  enrollment: { x: 82, y: 44 },
  payments: { x: 5, y: 58 },
  notices: { x: 68, y: 70 },
  meetings: { x: 28, y: 78 },
};

/** Where each question starts before it settles (px offset and degrees). */
const QUESTION_SCATTER = [
  { x: -40, y: 30, r: -6 },
  { x: 30, y: -20, r: 5 },
  { x: -20, y: 40, r: 4 },
  { x: 50, y: 20, r: -4 },
  { x: -60, y: -10, r: 3 },
  { x: 20, y: 50, r: -5 },
];

const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const clamp01 = (v: number) => Math.min(1, Math.max(0, v));

@Component({
  selector: 'app-landing',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, InView, ProductFrame, PricingCalculator, TranslatePipe],
  templateUrl: './landing.html',
  styleUrl: './landing.scss',
  host: { class: 'can-reveal' },
})
export class Landing {
  private readonly hero = viewChild.required<ElementRef<HTMLElement>>('hero');
  private readonly stage = viewChild.required<ElementRef<HTMLElement>>('stage');
  private readonly chips = viewChildren<ElementRef<HTMLElement>>('chip');
  private readonly tabs = viewChildren<ElementRef<HTMLElement>>('tab');

  protected readonly title = computed(() => translate('pub.hero.title'));
  protected readonly headline = computed(() => this.title().split(' '));
  protected readonly modules = MODULES.map((m) => ({ ...m, ...SCATTER[m.id] }));
  protected readonly questions = STUDENT_QUESTIONS.map((text, i) => ({ text, ...QUESTION_SCATTER[i] }));
  protected readonly systems = TODAY_SYSTEMS;
  protected readonly pillars = PILLARS;
  protected readonly roles = ROLES;
  protected readonly structure = STRUCTURE;
  protected readonly indicators = INDICATORS;

  protected readonly role = signal<Role>(ROLES[0]);
  protected readonly tabIndicator = signal({ x: 0, w: 0 });
  /** Replays the role copy's entrance when the role changes. */
  protected readonly swapping = signal(false);

  private targets: { dx: number; dy: number }[] = [];
  private frame = 0;

  constructor() {
    const destroyRef = inject(DestroyRef);

    afterNextRender(() => {
      const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
      const onResize = () => {
        this.measureTargets();
        this.measureTab();
        this.schedule();
      };
      const onScroll = () => this.schedule();

      this.measureTab();
      if (reduced) {
        this.hero().nativeElement.style.setProperty('--p', '1');
      } else {
        this.measureTargets();
        this.schedule();
        window.addEventListener('scroll', onScroll, { passive: true });
        document.fonts?.ready.then(onResize);
      }
      window.addEventListener('resize', onResize);

      destroyRef.onDestroy(() => {
        cancelAnimationFrame(this.frame);
        window.removeEventListener('scroll', onScroll);
        window.removeEventListener('resize', onResize);
      });
    });
  }

  protected selectRole(role: Role): void {
    if (role.id === this.role().id) return;
    this.role.set(role);
    this.swapping.set(false);
    requestAnimationFrame(() => this.swapping.set(true));
    requestAnimationFrame(() => this.measureTab());
  }

  protected onTabKey(event: KeyboardEvent, index: number): void {
    const last = this.roles.length - 1;
    let next: number | null = null;
    if (event.key === 'ArrowRight') next = index === last ? 0 : index + 1;
    else if (event.key === 'ArrowLeft') next = index === 0 ? last : index - 1;
    else if (event.key === 'Home') next = 0;
    else if (event.key === 'End') next = last;
    if (next === null) return;

    event.preventDefault();
    this.selectRole(this.roles[next]);
    this.tabs()[next]?.nativeElement.focus();
  }

  protected inScope(index: number): boolean {
    return index >= this.role().from;
  }

  /** Card spotlight follows the pointer. */
  protected spotlight(event: PointerEvent): void {
    const card = event.currentTarget as HTMLElement;
    const rect = card.getBoundingClientRect();
    card.style.setProperty('--mx', `${event.clientX - rect.left}px`);
    card.style.setProperty('--my', `${event.clientY - rect.top}px`);
  }

  private schedule(): void {
    if (!this.frame) this.frame = requestAnimationFrame(() => this.update());
  }

  /**
   * Scroll drives the hero: the frame straightens and each scattered module
   * travels into its place in the sidebar, one slightly after another.
   */
  private update(): void {
    this.frame = 0;
    const p = clamp01(window.scrollY / (window.innerHeight * 0.55));
    this.hero().nativeElement.style.setProperty('--p', p.toFixed(3));

    this.chips().forEach((chip, i) => {
      const target = this.targets[i];
      if (!target) return;
      const t = easeInOut(clamp01((p - i * 0.035) / 0.7));
      const el = chip.nativeElement;
      el.style.transform = `translate(${target.dx * t}px, ${target.dy * t}px) scale(${1 - 0.18 * t})`;
      el.style.opacity = String(clamp01((0.96 - t) * 7));
    });
  }

  /** Offsets from each chip's resting spot to its sidebar item, ignoring transforms. */
  private measureTargets(): void {
    const stage = this.stage().nativeElement;
    const center = { x: stage.offsetWidth / 2, y: stage.offsetHeight / 3 };

    this.targets = this.chips().map((chip) => {
      const el = chip.nativeElement;
      const id = el.dataset['module'];
      const item = stage.querySelector<HTMLElement>(`[data-module="${id}"]`);
      const from = { x: el.offsetLeft, y: el.offsetTop };
      const to = item && item.offsetParent ? this.offsetWithin(item, stage) : center;
      return { dx: to.x - from.x, dy: to.y - from.y };
    });
  }

  private offsetWithin(el: HTMLElement, ancestor: HTMLElement): { x: number; y: number } {
    let x = 0;
    let y = 0;
    let node: HTMLElement | null = el;
    while (node && node !== ancestor) {
      x += node.offsetLeft;
      y += node.offsetTop;
      node = node.offsetParent as HTMLElement | null;
    }
    return { x, y };
  }

  private measureTab(): void {
    const index = this.roles.findIndex((r) => r.id === this.role().id);
    const tab = this.tabs()[index]?.nativeElement;
    if (tab) this.tabIndicator.set({ x: tab.offsetLeft, w: tab.offsetWidth });
  }
}
