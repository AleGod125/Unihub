import { ChangeDetectionStrategy, Component, inject, input } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatGrade, formatPct } from '../../../shared/format/format';

@Component({
  selector: 'app-roster-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [RouterLink, TranslatePipe],
  template: `
    <section class="panel">
      <div class="panel-header">
        <div><h2>{{ 'doc.roster.title' | t }}</h2><p>{{ 'doc.roster.lead' | t }}</p></div>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead><tr><th scope="col">{{ 'doc.roster.student' | t }}</th><th scope="col">{{ 'doc.roster.code' | t }}</th><th scope="col" class="num">{{ 'doc.average' | t }}</th><th scope="col" class="num">{{ 'doc.attendance' | t }}</th><th scope="col" class="num">{{ 'doc.roster.absences' | t }}</th><th scope="col">{{ 'doc.roster.followUp' | t }}</th></tr></thead>
          <tbody>
            @for (r of rows.value() ?? []; track r.enrollmentId) {
              <tr>
                <td><span class="person"><a [routerLink]="['/docencia/estudiantes', r.studentId]">{{ r.name }}</a><small>{{ r.email }}</small></span></td>
                <td class="muted">{{ r.code }}</td>
                <td class="num">{{ grade(r.average) }}</td>
                <td class="num">{{ pct(r.attendanceRate) }}</td>
                <td class="num">{{ r.absences }}</td>
                <td>@if (r.atRisk) { <span class="status" data-status="error">{{ 'doc.roster.needsSupport' | t }}</span> } @else { <span class="muted">—</span> }</td>
              </tr>
            } @empty {
              <tr><td colspan="6">@if (rows.isLoading()) { <div class="skeleton-block" style="height: 2rem"></div> } @else { <span class="muted">{{ 'doc.noStudents' | t }}</span> }</td></tr>
            }
          </tbody>
        </table>
      </div>
    </section>
  `,
})
export class RosterPanel {
  private readonly api = inject(AcademicApi);
  readonly sectionId = input.required<string>();
  protected readonly rows = rxResource({ params: () => this.sectionId(), stream: ({ params }) => this.api.roster(params) });
  protected readonly grade = formatGrade;
  protected readonly pct = formatPct;
}
