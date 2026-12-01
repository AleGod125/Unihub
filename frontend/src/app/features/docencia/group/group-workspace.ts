import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { apiMessage } from '../../../core/auth/auth.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { weekdayShort } from '../weekday';
import { AttendancePanel } from './attendance-panel';
import { CoursePanel } from './course-panel';
import { GradebookPanel } from './gradebook-panel';
import { MeetingsPanel } from './meetings-panel';
import { RosterPanel } from './roster-panel';

type Tab = 'curso' | 'estudiantes' | 'asistencia' | 'notas' | 'reuniones';
const TABS: { id: Tab; label: string }[] = [
  { id: 'curso', label: 'doc.tab.course' },
  { id: 'estudiantes', label: 'doc.tab.students' },
  { id: 'asistencia', label: 'doc.tab.attendance' },
  { id: 'notas', label: 'doc.tab.grades' },
  { id: 'reuniones', label: 'doc.tab.meetings' },
];

/** Everything a professor does with one group, one tab at a time. */
@Component({
  selector: 'app-group-workspace',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe, RosterPanel, GradebookPanel, AttendancePanel, CoursePanel, MeetingsPanel],
  template: `
    <section class="page" aria-labelledby="group-title">
      @if (section.error()) {
        <p class="error-state" role="alert">{{ 'doc.ws.noAccess' | t }}</p>
      } @else if (section.value(); as s) {
        <header class="page-header">
          <div>
            <nav class="breadcrumb" [attr.aria-label]="'doc.breadcrumb' | t"><a routerLink="/docencia/grupos">{{ 'nav.myCourses' | t }}</a><span aria-hidden="true">/</span><span>{{ s.subject.name }}</span></nav>
            <h1 id="group-title">{{ s.subject.name }} <span class="title-muted">· {{ 'doc.group' | t: { code: s.groupCode } }}</span></h1>
            <p>
              {{ s.program.name }} · {{ 'doc.n.students' | t: { count: s.enrolled } }} ·
              @for (m of s.meetings; track $index) {
                <span class="slot-chip">{{ day(m.weekday) }} {{ m.startsAt }}–{{ m.endsAt }}@if (m.room) { · {{ m.room }}}</span>
              }
            </p>
          </div>
          <span class="row-actions">
            <button type="button" class="btn btn--ghost btn--small" (click)="openChannel()">{{ 'doc.ws.channel' | t }}</button>
            @if (s.canTeach) {
              <button type="button" class="btn btn--light btn--small" [attr.aria-disabled]="starting()" (click)="startLive()">{{ (starting() ? 'doc.creatingRoom' : 'doc.ws.startCall') | t }}</button>
            }
          </span>
        </header>
        @if (channelError(); as e) {
          <p class="form-error" role="alert">{{ e }}</p>
        }
        @if (live(); as url) {
          <p class="success-line" role="status">{{ 'doc.liveCreated' | t }} <a class="link-inline" [href]="url" target="_blank" rel="noopener noreferrer">{{ 'doc.openRoom' | t }}</a></p>
        }
        @if (!s.period.isCurrent) {
          <p class="note">
            <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 14.5a6.5 6.5 0 1 0 0-13 6.5 6.5 0 0 0 0 13ZM8 7.5v3.5M8 5h.01" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" /></svg>
            {{ 'doc.ws.historic' | t: { code: s.period.code } }}
          </p>
        }

        <div class="seg tabs" role="tablist" [attr.aria-label]="'doc.ws.sectionsAria' | t">
          @for (t of tabs; track t.id) {
            <button type="button" role="tab" [id]="'tab-' + t.id" [attr.aria-selected]="tab() === t.id" [attr.aria-controls]="'panel-' + t.id" (click)="select(t.id)">{{ t.label | t }}</button>
          }
        </div>

        <div role="tabpanel" [id]="'panel-' + tab()" [attr.aria-labelledby]="'tab-' + tab()" class="tab-panel">
          @switch (tab()) {
            @case ('curso') { <app-course-panel [sectionId]="s.id" [canTeach]="s.canTeach" /> }
            @case ('estudiantes') { <app-roster-panel [sectionId]="s.id" /> }
            @case ('asistencia') { <app-attendance-panel [sectionId]="s.id" [periodEndsOn]="s.period.endsOn" /> }
            @case ('notas') { <app-gradebook-panel [sectionId]="s.id" /> }
            @case ('reuniones') { <app-meetings-panel [sectionId]="s.id" [canTeach]="s.canTeach" /> }
          }
        </div>
      } @else {
        <div class="skeleton-block" style="height: 3rem; width: 50%"></div>
        <div class="skeleton-block" style="height: 20rem"></div>
      }
    </section>
  `,
})
export class GroupWorkspace {
  private readonly api = inject(AcademicApi);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  readonly id = input.required<string>();

  protected readonly tabs = TABS;
  protected readonly day = weekdayShort;
  // "actividades" was the old name of the Curso tab; links and bookmarks keep working.
  protected readonly tab = signal<Tab>(this.initialTab());
  protected readonly section = rxResource({ params: () => this.id(), stream: ({ params }) => this.api.section(params) });
  protected readonly channelError = signal<string | null>(null);
  protected readonly starting = signal(false);
  protected readonly live = signal<string | null>(null);

  private initialTab(): Tab {
    const asked = this.route.snapshot.queryParamMap.get('tab');
    return TABS.some((t) => t.id === asked) ? (asked as Tab) : 'curso';
  }

  protected startLive(): void {
    this.starting.set(true);
    this.channelError.set(null);
    this.live.set(null);
    this.api.startMeetingNow(this.id()).subscribe({
      next: (m) => {
        this.starting.set(false);
        this.live.set(m.joinUrl);
        if (m.joinUrl) window.open(m.joinUrl, '_blank', 'noopener,noreferrer');
      },
      error: (err) => {
        this.starting.set(false);
        this.channelError.set(apiMessage(err));
      },
    });
  }

  protected select(tab: Tab): void {
    this.tab.set(tab);
    this.router.navigate([], { queryParams: { tab }, replaceUrl: true });
  }

  protected openChannel(): void {
    this.api.sectionConversation(this.id()).subscribe({
      next: (c) => this.router.navigate(['/docencia/mensajes'], { queryParams: { c: c.id } }),
      error: (err) => this.channelError.set(apiMessage(err)),
    });
  }
}
