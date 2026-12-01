import { ChangeDetectionStrategy, Component, input, model } from '@angular/core';

let nextId = 0;

/** A titled panel that opens and closes in place (Corte 1, General…). The header is the only control. */
@Component({
  selector: 'app-disclosure',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './disclosure.html',
  styleUrl: './disclosure.scss',
})
export class Disclosure {
  readonly title = input.required<string>();
  /** A short summary shown at the right of the header ("3 actividades · 1 por entregar"). */
  readonly meta = input<string>('');
  readonly open = model(false);
  protected readonly bodyId = `disclosure-${nextId++}`;
}
