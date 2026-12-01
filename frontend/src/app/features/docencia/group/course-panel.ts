import { NgTemplateOutlet } from '@angular/common';
import { ChangeDetectionStrategy, Component, computed, inject, input, signal } from '@angular/core';
import { rxResource } from '@angular/core/rxjs-interop';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AcademicApi } from '../../../core/api/academic-api.service';
import { ActivityView } from '../../../core/api/academic.models';
import { apiMessage } from '../../../core/auth/auth.service';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatBytes, formatDateTime, formatDue } from '../../../shared/format/format';
import { Disclosure } from '../../../shared/ui/disclosure/disclosure';

const KIND: Record<string, string> = { tarea: 'doc.kind.tarea', proyecto: 'doc.kind.proyecto', material: 'doc.kind.material' };
const CUTS = [1, 2, 3];
type Preset = 'presentacion' | 'cv' | 'material';
type Editor = { mode: 'create' | 'edit'; id?: string; preset?: Preset };

/** `YYYY-MM-DDTHH:mm` in local time, what a datetime-local input expects. */
function toLocalInput(iso: string | null): string {
  if (!iso) return '';
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** The course as the professor sees it: a General space and three cortes, each a collapsible list of activities. */
@Component({
  selector: 'app-course-panel',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [FormsModule, RouterLink, NgTemplateOutlet, Disclosure, TranslatePipe],
  templateUrl: './course-panel.html',
  styleUrl: './course-panel.scss',
})
export class CoursePanel {
  private readonly api = inject(AcademicApi);
  readonly sectionId = input.required<string>();
  readonly canTeach = input(false);

  protected readonly list = rxResource({ params: () => this.sectionId(), stream: ({ params }) => this.api.activities(params) });
  protected readonly cuts = CUTS;
  protected readonly kind = KIND;
  protected readonly due = formatDue;
  protected readonly when = formatDateTime;
  protected readonly size = formatBytes;

  protected readonly general = computed(() => (this.list.value() ?? []).filter((a) => a.cut === null));
  protected byCut(cut: number): ActivityView[] {
    return (this.list.value() ?? []).filter((a) => a.cut === cut);
  }

  /** The corte worth having open: where the next deadline falls, else the latest one with activities, else the first. */
  protected readonly currentCut = computed(() => {
    const dated = (this.list.value() ?? []).filter((a) => a.cut !== null && a.kind !== 'material');
    const now = Date.now();
    const next = dated
      .filter((a) => a.dueAt && new Date(a.dueAt).getTime() >= now)
      .sort((a, b) => new Date(a.dueAt!).getTime() - new Date(b.dueAt!).getTime())[0];
    if (next) return next.cut as number;
    const used = dated.map((a) => a.cut as number);
    return used.length ? Math.max(...used) : 1;
  });
  private readonly overrides = signal<Record<number, boolean>>({});
  protected isOpen(key: number): boolean {
    return this.overrides()[key] ?? (key === 0 || key === this.currentCut());
  }
  protected setOpen(key: number, open: boolean): void {
    this.overrides.update((o) => ({ ...o, [key]: open }));
  }

  protected meta(items: ActivityView[], noun: 'materials' | 'activities'): string {
    if (!items.length) return translate('doc.course.empty');
    const pending = items.reduce((sum, a) => sum + (a.pendingReview ?? 0), 0);
    return translate(`doc.course.n.${noun}`, { count: items.length }) + (pending ? ` · ${translate('doc.toReviewN', { count: pending })}` : '');
  }

  // One inline editor at a time: it opens in the corte (or in the row) it belongs to.
  protected readonly editor = signal<Editor | null>(null);
  protected readonly editorCut = signal<number | null>(null);
  protected readonly saving = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly message = signal<string | null>(null);
  protected readonly confirmDeleteId = signal<string | null>(null);
  protected form = this.blank(1);
  protected files: File[] = [];

  private blank(cut: number | null) {
    return { kind: cut === null ? 'material' : 'tarea', title: '', description: '', instructions: '', dueAt: '', maxScore: 5 as number | null, acceptsFiles: true, acceptsText: true, publish: true, cut };
  }

  protected startCreate(cut: number | null, preset?: Preset): void {
    this.form = this.blank(cut);
    if (preset === 'presentacion') this.form.title = translate('doc.course.introTitle');
    if (preset === 'cv') this.form.title = translate('doc.course.cvTitle');
    this.files = [];
    this.error.set(null);
    this.message.set(null);
    this.confirmDeleteId.set(null);
    this.editorCut.set(cut);
    this.editor.set({ mode: 'create', preset });
    this.setOpen(cut ?? 0, true);
  }

  protected startEdit(a: ActivityView): void {
    this.form = {
      kind: a.kind, title: a.title, description: a.description ?? '', instructions: a.instructions ?? '', dueAt: toLocalInput(a.dueAt),
      maxScore: a.maxScore, acceptsFiles: a.acceptsFiles, acceptsText: a.acceptsText, publish: a.status === 'publicada', cut: a.cut,
    };
    this.files = [];
    this.error.set(null);
    this.message.set(null);
    this.confirmDeleteId.set(null);
    this.editorCut.set(a.cut);
    this.editor.set({ mode: 'edit', id: a.id });
  }

  protected cancelEditor(): void {
    this.editor.set(null);
    this.error.set(null);
  }

  protected pick(event: Event): void {
    this.files = Array.from((event.target as HTMLInputElement).files ?? []);
  }

  protected save(): void {
    const editor = this.editor();
    if (!editor) return;
    const f = this.form;
    const material = f.kind === 'material';
    if (f.title.trim().length < 3) return this.error.set(translate('doc.course.errTitle'));
    if (editor.preset === 'presentacion' && !f.description.trim()) return this.error.set(translate('doc.course.errIntro'));
    if (editor.preset === 'cv' && !this.files.length) return this.error.set(translate('doc.course.errCv'));
    this.saving.set(true);
    this.error.set(null);
    const shared = { title: f.title.trim(), description: f.description || null, instructions: f.instructions || null, cut: f.cut };
    const timed = material
      ? {}
      : { dueAt: f.dueAt ? new Date(f.dueAt).toISOString() : null, maxScore: Number(f.maxScore) || null, acceptsFiles: f.acceptsFiles, acceptsText: f.acceptsText };
    const request =
      editor.mode === 'create'
        ? this.api.createActivity(this.sectionId(), { kind: f.kind, publish: f.publish, ...shared, ...timed })
        : this.api.updateActivity(editor.id!, { ...shared, ...timed, publish: f.publish });
    request.subscribe({
      next: (activity) => {
        const done = () => {
          this.saving.set(false);
          this.editor.set(null);
          this.message.set(
            editor.mode === 'edit'
              ? translate('doc.course.msgUpdated', { title: activity.title })
              : translate(f.publish ? 'doc.course.msgPublished' : 'doc.course.msgDraft', { title: activity.title }),
          );
          this.list.reload();
        };
        if (this.files.length) {
          this.api.attachFiles(activity.id, this.files).subscribe({ next: done, error: (err) => { this.saving.set(false); this.error.set(apiMessage(err)); } });
        } else done();
      },
      error: (err) => {
        this.saving.set(false);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected publish(id: string): void {
    this.api.updateActivity(id, { publish: true }).subscribe({
      next: () => this.list.reload(),
      error: (err) => this.error.set(apiMessage(err)),
    });
  }

  protected remove(id: string): void {
    this.api.deleteActivity(id).subscribe({
      next: () => {
        this.confirmDeleteId.set(null);
        this.list.reload();
      },
      error: (err) => {
        this.confirmDeleteId.set(null);
        this.error.set(apiMessage(err));
      },
    });
  }

  protected fileUrl(id: string): string {
    return this.api.fileUrl(id);
  }
}
