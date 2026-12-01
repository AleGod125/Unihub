import { Directive, DestroyRef, ElementRef, afterNextRender, inject, output } from '@angular/core';

/**
 * Tracks an element against the viewport.
 * - Adds `is-in` the first time it enters (one-shot reveals).
 * - Toggles `is-visible` while it is on screen, so looping animations can
 *   pause off screen (`animation-play-state`).
 * The host enables reveals by adding `can-reveal` to an ancestor, so content
 * stays visible when scripts never run.
 */
@Directive({ selector: '[appInView]' })
export class InView {
  readonly visibleChange = output<boolean>();

  constructor() {
    const el = inject<ElementRef<HTMLElement>>(ElementRef).nativeElement;
    const destroyRef = inject(DestroyRef);

    afterNextRender(() => {
      if (typeof IntersectionObserver === 'undefined') {
        el.classList.add('is-in', 'is-visible');
        return;
      }
      const observer = new IntersectionObserver(
        ([entry]) => {
          if (!entry) return;
          if (entry.isIntersecting) el.classList.add('is-in');
          el.classList.toggle('is-visible', entry.isIntersecting);
          this.visibleChange.emit(entry.isIntersecting);
        },
        { rootMargin: '0px 0px -10% 0px' },
      );
      observer.observe(el);
      destroyRef.onDestroy(() => observer.disconnect());
    });
  }
}
