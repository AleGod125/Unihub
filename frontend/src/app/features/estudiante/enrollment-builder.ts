import { ChangeDetectionStrategy, Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { AcademicApi } from '../../core/api/academic-api.service';
import { EnrollmentOffer, GroupCard } from '../../core/api/academic.models';

type OfferSubject = EnrollmentOffer['subjects'][number];
import { apiMessage } from '../../core/auth/auth.service';
import { translate } from '../../core/i18n/i18n';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { RouterLink } from '@angular/router';
import { formatCop } from '../../shared/format/format';
import { WeekBlock, WeekGrid } from '../../shared/ui/week-grid/week-grid';
import { EnrollmentSteps } from './enrollment-steps';
import { dayName, dayShort } from './weekday';

function toMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(':').map(Number);
  return h * 60 + m;
}

function clash(a: GroupCard, b: GroupCard): string | null {
  for (const ma of a.meetings) {
    for (const mb of b.meetings) {
      if (ma.weekday === mb.weekday && toMinutes(ma.startsAt) < toMinutes(mb.endsAt) && toMinutes(mb.startsAt) < toMinutes(ma.endsAt)) {
        return translate('est.en.clash', { a: a.subject.name, ac: a.groupCode, b: b.subject.name, bc: b.groupCode, day: dayName(ma.weekday) });
      }
    }
  }
  return null;
}

const MODALITY = new Set(['presencial', 'virtual', 'hibrida']);

/**
 * Semester enrolment: compare the published groups of each subject, watch the
 * week fill in as you choose, and confirm everything at once. Conflicts are
 * explained before confirming and checked again by the server under lock.
 * Step 2 of enrolling (step 1 is the semester validation): the server gates the offer by standing; this page
 * only marks the pending required subjects and blocks confirming until they are chosen.
 */
@Component({
  selector: 'app-enrollment-builder',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [WeekGrid, RouterLink, TranslatePipe, EnrollmentSteps],
  templateUrl: './enrollment-builder.html',
  styleUrl: './enrollment-builder.scss',
})
export class EnrollmentBuilder {
  private readonly api = inject(AcademicApi);
  private readonly summary = viewChild<ElementRef<HTMLElement>>('problemsBox');

  protected readonly offer = rxResource({ stream: () => this.api.enrollmentOffer() });
  protected readonly standing = rxResource({ stream: () => this.api.enrollmentStanding() });
  protected readonly cop = formatCop;
  /** subjectId → chosen group id */
  protected readonly chosen = signal<Record<string, string>>({});
  protected readonly hovered = signal<GroupCard | null>(null);
  protected readonly confirming = signal(false);
  protected readonly serverProblems = signal<string[]>([]);
  protected readonly error = signal<string | null>(null);
  protected readonly done = signal<{ period: string; sections: number; credits: number; extraAmount: number; autoAssigned?: boolean } | null>(null);
  protected readonly day = dayShort;

  private readonly groupsById = computed(() => {
    const map = new Map<string, GroupCard>();
    for (const s of this.offer.value()?.subjects ?? []) for (const g of s.groups) map.set(g.id, g);
    return map;
  });

  protected readonly selected = computed(() =>
    Object.values(this.chosen()).map((id) => this.groupsById().get(id)!).filter(Boolean),
  );
  protected readonly credits = computed(() => this.selected().reduce((a, g) => a + g.subject.credits, 0));

  protected readonly conflicts = computed(() => {
    const list = this.selected();
    const problems: string[] = [];
    const clashing = new Set<string>();
    for (let i = 0; i < list.length; i++) {
      if (list[i].seatsLeft === 0) problems.push(translate('est.en.full', { group: list[i].groupCode, subject: list[i].subject.name }));
      for (let j = i + 1; j < list.length; j++) {
        const text = clash(list[i], list[j]);
        if (text) {
          problems.push(text);
          clashing.add(list[i].id);
          clashing.add(list[j].id);
        }
      }
    }
    return { problems, clashing };
  });

  /** What a hovered card would clash with, before choosing it. */
  protected readonly hoverClash = computed(() => {
    const h = this.hovered();
    if (!h) return null;
    const other = this.selected().find((g) => g.subject.id !== h.subject.id && clash(h, g));
    return other ? clash(h, other) : null;
  });

  protected readonly levels = computed(() => {
    const map = new Map<number, OfferSubject[]>();
    for (const s of this.offer.value()?.subjects ?? []) map.set(s.level, [...(map.get(s.level) ?? []), s]);
    return [...map.entries()].sort((a, b) => a[0] - b[0]);
  });

  /** Lost subjects not chosen yet: nivelación and repetition both require them, so confirming waits for them. */
  protected readonly pendingLost = computed(() => (this.offer.value()?.subjects ?? []).filter((s) => s.lost && !this.chosen()[s.id]));
  protected readonly needText = computed(() => {
    const names = this.pendingLost().map((s) => s.name).join(', ');
    const standing = this.offer.value()?.standing;
    return names && (standing === 'nivelacion' || standing === 'repite') ? translate(`est.prog.need.${standing}`, { names }) : '';
  });

  protected readonly blocks = computed<WeekBlock[]>(() => {
    const { clashing } = this.conflicts();
    const blocks: WeekBlock[] = this.selected().flatMap((g) =>
      g.meetings.map((m, i) => ({
        id: `${g.id}-${i}`, weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt, title: g.subject.name,
        detail: [translate('est.group', { code: g.groupCode }), m.room].filter(Boolean).join(' · '), tone: clashing.has(g.id) ? ('conflict' as const) : ('default' as const),
      })),
    );
    const h = this.hovered();
    if (h && this.chosen()[h.subject.id] !== h.id) {
      blocks.push(...h.meetings.map((m, i) => ({
        id: `preview-${h.id}-${i}`, weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt, title: h.subject.name,
        detail: translate('est.en.previewTag', { code: h.groupCode }), tone: 'preview' as const,
      })));
    }
    return blocks;
  });

  protected readonly confirmedBlocks = computed<WeekBlock[]>(() =>
    (this.offer.value()?.confirmed ?? []).flatMap((g) =>
      g.meetings.map((m, i) => ({ id: `${g.id}-${i}`, weekday: m.weekday, startsAt: m.startsAt, endsAt: m.endsAt, title: g.subject.name, detail: translate('est.group', { code: g.groupCode }) })),
    ),
  );

  protected modalityLabel(value: string): string {
    return MODALITY.has(value) ? translate(`est.mod.${value}`) : value;
  }

  protected toggle(group: GroupCard): void {
    this.serverProblems.set([]);
    this.error.set(null);
    this.chosen.update((c) => {
      const next = { ...c };
      if (next[group.subject.id] === group.id) delete next[group.subject.id];
      else next[group.subject.id] = group.id;
      return next;
    });
  }

  protected isChosen(group: GroupCard): boolean {
    return this.chosen()[group.subject.id] === group.id;
  }

  protected wouldClash(group: GroupCard): boolean {
    if (this.isChosen(group)) return this.conflicts().clashing.has(group.id);
    return this.selected().some((g) => g.subject.id !== group.subject.id && !!clash(group, g));
  }

  /** First semester only: no picker, the university assigns the groups when the student confirms. */
  protected confirmAuto(): void {
    this.confirming.set(true);
    this.error.set(null);
    this.api.confirmEnrollment([]).subscribe({
      next: (r) => {
        this.confirming.set(false);
        this.done.set(r);
        this.offer.reload();
      },
      error: (err) => {
        this.confirming.set(false);
        this.error.set(apiMessage(err));
        this.offer.reload();
      },
    });
  }

  protected confirm(): void {
    const ids = this.selected().map((g) => g.id);
    if (!ids.length || this.conflicts().problems.length || this.pendingLost().length) {
      this.summary()?.nativeElement.focus();
      return;
    }
    this.confirming.set(true);
    this.serverProblems.set([]);
    this.error.set(null);
    this.api.confirmEnrollment(ids).subscribe({
      next: (r) => {
        this.confirming.set(false);
        this.done.set(r);
        this.chosen.set({});
        this.offer.reload();
      },
      error: (err) => {
        this.confirming.set(false);
        const problems = err?.error?.error?.details?.problems as string[] | undefined;
        if (problems?.length) this.serverProblems.set(problems);
        else this.error.set(apiMessage(err));
        // Seats may have changed while choosing: refresh the counts.
        this.offer.reload();
        requestAnimationFrame(() => this.summary()?.nativeElement.focus());
      },
    });
  }
}
