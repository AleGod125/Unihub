import { Injectable, inject, signal } from '@angular/core';
import { AcademicApi } from '../api/academic-api.service';
import { LiveMeeting } from '../api/academic.models';

const POLL_MS = 20_000;

/** One entry per group: if a professor opened several rooms, the newest is the one to join. */
function latestPerSection(items: LiveMeeting[]): LiveMeeting[] {
  const bySection = new Map<string, LiveMeeting>();
  for (const m of items) {
    const seen = bySection.get(m.sectionId);
    if (!seen || m.startsAt > seen.startsAt) bySection.set(m.sectionId, m);
  }
  return [...bySection.values()];
}

/** Rooms that are on right now in my groups. Polls while the tab is visible; call start() once from the shell. */
@Injectable({ providedIn: 'root' })
export class LiveMeetingsService {
  private readonly api = inject(AcademicApi);
  private timer: ReturnType<typeof setInterval> | null = null;
  readonly live = signal<LiveMeeting[]>([]);

  start(): void {
    if (this.timer) return;
    this.refresh();
    this.timer = setInterval(() => {
      if (document.visibilityState === 'visible') this.refresh();
    }, POLL_MS);
    document.addEventListener('visibilitychange', () => document.visibilityState === 'visible' && this.refresh());
  }

  refresh(): void {
    this.api.liveMeetings().subscribe({ next: (items) => this.live.set(latestPerSection(items)), error: () => this.live.set([]) });
  }
}
