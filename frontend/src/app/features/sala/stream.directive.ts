import { Directive, ElementRef, effect, inject, input } from '@angular/core';

/** Binds a MediaStream to a <video> element. */
@Directive({ selector: 'video[appStream]' })
export class StreamDirective {
  readonly stream = input<MediaStream | null>(null, { alias: 'appStream' });
  private readonly el = inject<ElementRef<HTMLVideoElement>>(ElementRef).nativeElement;

  constructor() {
    effect(() => {
      const stream = this.stream();
      if (this.el.srcObject !== stream) this.el.srcObject = stream;
      if (stream) void this.el.play().catch(() => {});
    });
  }
}
