import { signal } from '@angular/core';

export type MediaProblem = 'denied' | 'missing' | 'failed' | 'insecure' | null;

function classify(error: unknown): MediaProblem {
  const name = (error as DOMException | undefined)?.name;
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'denied';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'missing';
  return 'failed';
}

/** My own microphone, camera and screen. A stopped camera really releases the device (the light goes off). */
export class LocalMedia {
  mic: MediaStreamTrack | null = null;
  cam: MediaStreamTrack | null = null;
  screen: MediaStreamTrack | null = null;

  readonly micOn = signal(false);
  readonly camOn = signal(false);
  readonly sharing = signal(false);
  readonly problem = signal<MediaProblem>(null);
  /** What my own tile shows: the screen when sharing, otherwise the camera. */
  readonly preview = signal<MediaStream | null>(null);
  /** Called whenever a track is replaced, so live connections can swap what they send. */
  onChange: () => void = () => {};

  get video(): MediaStreamTrack | null {
    return this.screen ?? this.cam;
  }

  /** Asks for both devices; if the pair fails (no camera, say) it retries each one alone. */
  async start(): Promise<void> {
    if (!navigator.mediaDevices?.getUserMedia) {
      this.problem.set('insecure');
      return;
    }
    await this.setCam(true);
    const camProblem = this.problem();
    await this.setMic(true);
    if (camProblem) this.problem.set(camProblem);
  }

  async setMic(on: boolean): Promise<void> {
    if (on && !this.mic) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        this.mic = stream.getAudioTracks()[0] ?? null;
        this.problem.set(null);
      } catch (error) {
        this.problem.set(classify(error));
      }
    }
    if (this.mic) this.mic.enabled = on;
    this.micOn.set(on && !!this.mic);
    this.onChange();
  }

  async setCam(on: boolean): Promise<void> {
    if (on && !this.cam) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 } } });
        this.cam = stream.getVideoTracks()[0] ?? null;
        this.problem.set(null);
      } catch (error) {
        this.problem.set(classify(error));
      }
    } else if (!on && this.cam) {
      this.cam.stop();
      this.cam = null;
    }
    this.camOn.set(!!this.cam);
    this.refresh();
  }

  async startShare(): Promise<boolean> {
    if (!navigator.mediaDevices?.getDisplayMedia || this.screen) return false;
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({ video: true });
      this.screen = stream.getVideoTracks()[0] ?? null;
    } catch {
      return false; // the person dismissed the picker
    }
    if (!this.screen) return false;
    this.screen.onended = () => this.stopShare();
    this.sharing.set(true);
    this.refresh();
    return true;
  }

  stopShare(): void {
    if (!this.screen) return;
    this.screen.onended = null;
    this.screen.stop();
    this.screen = null;
    this.sharing.set(false);
    this.refresh();
  }

  stopAll(): void {
    for (const track of [this.mic, this.cam, this.screen]) track?.stop();
    this.mic = this.cam = this.screen = null;
    this.micOn.set(false);
    this.camOn.set(false);
    this.sharing.set(false);
    this.preview.set(null);
  }

  private refresh(): void {
    const track = this.video;
    this.preview.set(track ? new MediaStream([track]) : null);
    this.onChange();
  }
}
