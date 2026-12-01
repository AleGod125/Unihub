import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AdmissionsApi, PhotoKind } from '../../core/api/admissions.api';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { formatDateTime } from '../../shared/format/format';

/** One admission, read-only: the data and the three photos (served by the authorised endpoint). */
@Component({
  selector: 'app-admission-detail',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  templateUrl: './admission-detail.html',
  styleUrl: './admission-detail.scss',
})
export class AdmissionDetail {
  private readonly api = inject(AdmissionsApi);
  readonly id = input.required<string>();
  protected readonly data = rxResource({ params: () => this.id(), stream: ({ params }) => this.api.get(params) });
  protected readonly when = formatDateTime;
  protected readonly kinds: { kind: PhotoKind; label: string }[] = [
    { kind: 'front', label: 'adm.shot.front' },
    { kind: 'back', label: 'adm.shot.back' },
    { kind: 'face', label: 'adm.shot.face' },
  ];

  protected photo(kind: PhotoKind): string {
    return this.api.photoUrl(this.id(), kind);
  }
}
