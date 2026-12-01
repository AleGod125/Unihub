import { ChangeDetectionStrategy, Component, inject } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../core/api/academic-api.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatCop, formatDate } from '../../shared/format/format';
import { EnrollmentSteps } from './enrollment-steps';

/**
 * Step 1 of enrolling: where the student stands for the next semester (advance, level up with a surcharge,
 * repeat, or new) and which required subjects are still pending. No grades here: they live in Notas and Historial.
 */
@Component({
  selector: 'app-enrollment-standing',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe, EnrollmentSteps],
  templateUrl: './enrollment-standing.html',
  styleUrl: './enrollment-standing.scss',
})
export class EnrollmentStanding {
  private readonly api = inject(AcademicApi);
  protected readonly offer = rxResource({ stream: () => this.api.enrollmentOffer() });
  protected readonly standing = rxResource({ stream: () => this.api.enrollmentStanding() });
  protected readonly cop = formatCop;
  protected readonly date = formatDate;
}
