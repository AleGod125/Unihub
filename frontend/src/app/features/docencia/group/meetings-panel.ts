import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { MeetingRow } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatDateTime } from '../../../shared/format/format';

type Mode = 'integrada' | 'enlace' | 'presencial';
const MODE_LABEL: Record<Mode, string> = { integrada: 'doc.mt.mode.integrada', enlace: 'doc.mt.mode.enlace', presencial: 'doc.mt.mode.presencial' };

/** Video calls and meetings with the group: a UniHub room, a link the professor provides, or a place. */
@Component({
  selector: 'app-meetings-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, TranslatePipe],
  template: `
    <section class="panel">
      <div class="panel-header">
        <div><h2>{{ 'doc.mt.title' | t }}</h2><p>{{ 'doc.mt.lead' | t }}</p></div>
        @if (canTeach()) {
          <span class="row-actions wrap">
            <button type="button" class="btn btn--light btn--small" [attr.aria-disabled]="starting()" (click)="startNow()">{{ (starting() ? 'doc.creatingRoom' : 'doc.mt.startNow') | t }}</button>
            <button type="button" class="btn btn--ghost btn--small" [attr.aria-expanded]="creating()" (click)="creating.set(!creating())">{{ (creating() ? 'common.close' : 'doc.mt.schedule') | t }}</button>
          </span>
        }
      </div>
      @if (live(); as url) {
        <p class="success-line pad" role="status">{{ 'doc.liveCreated' | t }} <a class="link-inline" [href]="url" target="_blank" rel="noopener noreferrer">{{ 'doc.openRoom' | t }}</a></p>
      }
      @if (startError(); as e) {
        <p class="form-error pad" role="alert">{{ e }}</p>
      }
      @if (creating()) {
        <form class="inline-panel" (submit)="$event.preventDefault(); create()">
          <div class="form-row">
            <label class="field" style="flex: 2 1 16rem"><span>{{ 'doc.title' | t }}</span><input class="input" name="title" [(ngModel)]="form.title" maxlength="200" /></label>
            <label class="field" style="width: 13rem"><span>{{ 'doc.mt.start' | t }}</span><input class="input" type="datetime-local" name="startsAt" [(ngModel)]="form.startsAt" /></label>
            <label class="field" style="width: 8rem"><span>{{ 'doc.mt.duration' | t }}</span><input class="input" type="number" min="5" max="600" name="duration" [(ngModel)]="form.duration" /></label>
          </div>
          <div class="form-row">
            <div class="field">
              <span>{{ 'doc.mt.type' | t }}</span>
              <div class="seg compact" role="radiogroup" [attr.aria-label]="'doc.mt.typeAria' | t">
                @for (m of modes; track m) {
                  <button type="button" role="radio" [attr.aria-checked]="form.mode === m" [attr.aria-selected]="form.mode === m" (click)="form.mode = m">{{ label[m] | t }}</button>
                }
              </div>
            </div>
            @if (form.mode === 'enlace') {
              <label class="field" style="flex: 2 1 18rem"><span>{{ 'doc.mt.link' | t }}</span><input class="input" type="url" name="url" [(ngModel)]="form.joinUrl" placeholder="https://…" /></label>
            } @else if (form.mode === 'presencial') {
              <label class="field" style="flex: 2 1 18rem"><span>{{ 'doc.mt.place' | t }}</span><input class="input" name="location" [(ngModel)]="form.location" [placeholder]="'doc.mt.placePh' | t" /></label>
            }
          </div>
          @if (form.mode === 'integrada') {
            <p class="form-hint">{{ 'doc.mt.hint' | t }}</p>
          }
          @if (error(); as e) {
            <p class="form-error" role="alert">{{ e }}</p>
          }
          <div class="form-row"><button type="submit" class="btn btn--accent btn--small" [attr.aria-disabled]="saving()">{{ (saving() ? 'doc.mt.scheduling' : 'doc.mt.submit') | t }}</button></div>
        </form>
      }
      <ul class="meeting-list mlist">
        @for (m of ordered(); track m.id) {
          <li [class.is-cancelled]="m.status === 'cancelada'">
            <span class="when">{{ when(m.startsAt) }}<small>{{ 'doc.mt.minutes' | t: { count: m.durationMinutes } }}</small></span>
            <span class="what">
              <strong>{{ m.title }}</strong>
              <small>
                @if (m.status === 'cancelada') { {{ 'doc.mt.cancelled' | t }} }
                @else if (m.mode === 'presencial') { {{ m.location }} }
                @else { {{ label[m.mode] | t }} }
              </small>
            </span>
            <span class="row-actions wrap">
              @if (m.status === 'programada' && m.joinUrl) {
                <a class="btn btn--ghost btn--small" [href]="m.joinUrl" target="_blank" rel="noopener noreferrer">{{ (m.mode === 'integrada' ? 'doc.openRoom' : 'doc.mt.openLink') | t }}</a>
              }
              @if (canTeach() && m.status === 'programada') {
                @if (confirmId() === m.id) {
                  <button type="button" class="btn btn--danger-ghost btn--small" (click)="cancel(m.id)">{{ 'doc.mt.yesCancel' | t }}</button>
                  <button type="button" class="btn btn--ghost btn--small" (click)="confirmId.set(null)">{{ 'common.no' | t }}</button>
                } @else {
                  <button type="button" class="btn btn--danger-ghost btn--small" (click)="confirmId.set(m.id)">{{ 'common.cancel' | t }}</button>
                }
              }
            </span>
          </li>
        } @empty {
          <li class="muted">{{ 'doc.mt.empty' | t }}</li>
        }
      </ul>
    </section>
  `,
  styles: `
    .wrap {
      flex-wrap: wrap;
    }
    @media (max-width: 600px) {
      .mlist li {
        flex-wrap: wrap;
        gap: 0.375rem 0.75rem;
      }
      .mlist .when,
      .mlist .what {
        flex: 1 1 100%;
      }
    }
  `,
})
export class MeetingsPanel {
  private readonly api = inject(AcademicApi);
  readonly sectionId = input.required<string>();
  readonly canTeach = input(false);
  protected readonly list = rxResource({ params: () => this.sectionId(), stream: ({ params }) => this.api.meetings(params) });
  protected readonly creating = signal(false);
  protected readonly saving = signal(false);
  protected readonly starting = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly startError = signal<string | null>(null);
  protected readonly live = signal<string | null>(null);
  protected readonly confirmId = signal<string | null>(null);
  protected readonly modes: Mode[] = ['integrada', 'enlace', 'presencial'];
  protected readonly label = MODE_LABEL;
  protected form = this.blank();
  protected readonly when = formatDateTime;

  /** What is still ahead first (soonest on top), then what already happened (latest on top). */
  protected readonly ordered = computed<MeetingRow[]>(() => {
    const now = Date.now();
    const rows = this.list.value() ?? [];
    const ends = (m: MeetingRow) => new Date(m.startsAt).getTime() + m.durationMinutes * 60_000;
    const ahead = rows.filter((m) => ends(m) >= now).sort((a, b) => a.startsAt.localeCompare(b.startsAt));
    const past = rows.filter((m) => ends(m) < now).sort((a, b) => b.startsAt.localeCompare(a.startsAt));
    return [...ahead, ...past];
  });

  private blank() {
    return { title: '', startsAt: '', duration: 60, mode: 'integrada' as Mode, joinUrl: '', location: '' };
  }

  protected startNow(): void {
    this.starting.set(true);
    this.startError.set(null);
    this.live.set(null);
    this.api.startMeetingNow(this.sectionId()).subscribe({
      next: (m) => {
        this.starting.set(false);
        this.live.set(m.joinUrl);
        if (m.joinUrl) window.open(m.joinUrl, '_blank', 'noopener,noreferrer');
        this.list.reload();
      },
      error: (err) => {
        this.starting.set(false);
        this.startError.set(apiMessage(err));
      },
    });
  }

  protected create(): void {
    if (!this.form.title.trim() || !this.form.startsAt) {
      this.error.set(translate('doc.mt.errRequired'));
      return;
    }
    this.saving.set(true);
    this.error.set(null);
    this.api
      .createMeeting(this.sectionId(), {
        title: this.form.title.trim(), startsAt: new Date(this.form.startsAt).toISOString(), durationMinutes: Number(this.form.duration),
        mode: this.form.mode, joinUrl: this.form.mode === 'enlace' ? this.form.joinUrl : null, location: this.form.mode === 'presencial' ? this.form.location : null,
      })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.creating.set(false);
          this.form = this.blank();
          this.list.reload();
        },
        error: (err) => {
          this.saving.set(false);
          this.error.set(apiMessage(err));
        },
      });
  }

  protected cancel(id: string): void {
    this.api.cancelMeeting(id).subscribe(() => {
      this.confirmId.set(null);
      this.list.reload();
    });
  }
}
