import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { API_BASE_URL } from '../config/api.config';

export interface Period {
  code: string;
  startsOn: string;
  endsOn: string;
  isCurrent: boolean;
  hasData: boolean;
}

/** The academic period every rectoría view is filtered by. */
@Injectable({ providedIn: 'root' })
export class PeriodService {
  private readonly http = inject(HttpClient);
  private readonly base = inject(API_BASE_URL);

  readonly periods = signal<Period[]>([]);
  readonly selected = signal<string | null>(null);
  private readonly loaded = signal(false);
  /** No period at all: every view is filtered by one, so there is nothing any page could show. */
  readonly none = computed(() => this.loaded() && this.periods().length === 0);

  load(): void {
    if (this.periods().length) return;
    this.http.get<Period[]>(`${this.base}/periods`).subscribe((periods) => {
      this.periods.set(periods);
      this.loaded.set(true);
      if (!this.selected()) this.selected.set(periods.find((p) => p.isCurrent)?.code ?? periods.at(-1)?.code ?? null);
    });
  }

  isCurrent(code: string | null): boolean {
    return this.periods().find((p) => p.code === code)?.isCurrent ?? false;
  }
}
