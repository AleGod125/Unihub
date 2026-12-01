import { ChangeDetectionStrategy, Component, input } from '@angular/core';

/** UniHub mark: four strands (the separate systems) converging into one node. */
@Component({
  selector: 'app-brand-mark',
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <svg viewBox="0 0 40 28" aria-hidden="true" [attr.width]="size()" [attr.height]="size() * 0.7">
      <g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round">
        <path d="M1 3c10 0 14 11 24 11" />
        <path d="M1 10c9 0 13 4 24 4" opacity=".55" />
        <path d="M1 18c9 0 13-4 24-4" opacity=".55" />
        <path d="M1 25c10 0 14-11 24-11" />
      </g>
      <circle cx="30.5" cy="14" r="4.5" fill="var(--accent)" />
    </svg>
    @if (withName()) {
      <span class="name">UniHub</span>
    }
  `,
  styles: `
    :host {
      display: inline-flex;
      align-items: center;
      gap: 0.55rem;
      color: var(--text);
    }
    .name {
      font-size: 1rem;
      font-weight: 600;
      letter-spacing: -0.015em;
      color: var(--text);
    }
  `,
})
export class BrandMark {
  readonly size = input(28);
  readonly withName = input(true);
}
