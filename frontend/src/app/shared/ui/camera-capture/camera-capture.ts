import {
  ChangeDetectionStrategy,
  Component,
  DestroyRef,
  ElementRef,
  afterNextRender,
  computed,
  effect,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { translate } from '../../../core/i18n/i18n';
import { TranslatePipe } from '../../../core/i18n/translate.pipe';
import { formatBytes } from '../../format/format';

type Phase = 'idle' | 'live' | 'review' | 'accepted';
type Frame = { x: number; y: number; w: number; h: number };

const CARD_RATIO = 1.586; // ISO/IEC 7810 ID-1: the size of a cédula or a card
const FACE_RATIO = 0.78; // width / height of the oval
const MAX_SIDE = 1600;
const JPEG_QUALITY = 0.9;
const SAMPLE_W = 192;
// Live readiness needs this many consecutive good samples before the guide turns green: a steady
// hand/good light for a moment, not a single lucky frame.
const READY_STREAK = 2;
const SAMPLE_INTERVAL_MS = 350;

/** Mean brightness and a Laplacian-variance sharpness estimate over a grayscale sample. */
function measure(gray: Float32Array, w: number, h: number): { mean: number; variance: number } {
  let sum = 0;
  for (let i = 0; i < gray.length; i++) sum += gray[i];
  const mean = sum / gray.length;
  let lap = 0;
  let lapSq = 0;
  let n = 0;
  for (let y = 1; y < h - 1; y++) {
    for (let x = 1; x < w - 1; x++) {
      const i = y * w + x;
      const v = gray[i - 1] + gray[i + 1] + gray[i - w] + gray[i + w] - 4 * gray[i];
      lap += v;
      lapSq += v * v;
      n++;
    }
  }
  return { mean, variance: lapSq / n - (lap / n) ** 2 };
}

function toGray(ctx: CanvasRenderingContext2D, w: number, h: number): Float32Array {
  const px = ctx.getImageData(0, 0, w, h).data;
  const gray = new Float32Array(w * h);
  for (let i = 0; i < gray.length; i++) gray[i] = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
  return gray;
}

/** Same thresholds `inspect()` warns about, read instead as "legible enough to be worth capturing". */
function isLegible({ mean, variance }: { mean: number; variance: number }): boolean {
  return mean >= 55 && mean <= 225 && variance >= 25;
}

/**
 * Takes a photo with the device camera inside a guide frame (a card rectangle or a face oval) and
 * emits it as a JPEG File cropped to exactly what is inside the frame. If the camera is denied or
 * missing, a file input (with `capture` on phones) keeps the flow open.
 *
 * The brightness/sharpness check only warns about legibility; it does not verify identity.
 */
@Component({
  selector: 'app-camera-capture',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [TranslatePipe],
  templateUrl: './camera-capture.html',
  styleUrl: './camera-capture.scss',
})
export class CameraCapture {
  readonly kind = input<'document' | 'face'>('document');
  readonly label = input.required<string>();
  /** Facing mode to ask for first; documents default to the rear camera, faces to the front one. */
  readonly facing = input<'environment' | 'user' | null>(null);
  /** A file already accepted earlier (the parent keeps it when the step is left and re-entered). */
  readonly initial = input<File | null>(null);
  readonly captured = output<File | null>();

  private readonly stage = viewChild<ElementRef<HTMLElement>>('stage');
  private readonly video = viewChild<ElementRef<HTMLVideoElement>>('video');
  private readonly shutter = viewChild<ElementRef<HTMLButtonElement>>('shutter');

  protected readonly phase = signal<Phase>('idle');
  protected readonly starting = signal(false);
  protected readonly problem = signal<string | null>(null);
  protected readonly warnings = signal<string[]>([]);
  protected readonly status = signal('');
  protected readonly previewUrl = signal<string | null>(null);
  protected readonly cameras = signal<MediaDeviceInfo[]>([]);
  protected readonly frame = signal<Frame | null>(null);
  protected readonly file = signal<File | null>(null);
  /** True once the live feed inside the guide has been well-lit and in focus for a moment. */
  protected readonly ready = signal(false);
  protected readonly flash = signal(false);
  protected readonly isFace = computed(() => this.kind() === 'face');
  protected readonly facingMode = computed(() => this.facing() ?? (this.isFace() ? 'user' : 'environment'));
  protected readonly size = formatBytes;

  private stream: MediaStream | null = null;
  /** The running stream as a signal: the <video> only exists after the live phase renders. */
  private readonly live = signal<MediaStream | null>(null);
  private deviceIndex = -1;
  private observer: ResizeObserver | null = null;
  private pending: Blob | null = null;
  private sampleTimer: ReturnType<typeof setInterval> | null = null;
  private sampleCanvas: HTMLCanvasElement | null = null;
  private readyStreak = 0;

  constructor() {
    inject(DestroyRef).onDestroy(() => {
      this.stopStream();
      this.observer?.disconnect();
      this.revoke();
    });
    // Restore a photo accepted before this step was left.
    effect(() => {
      const initial = this.initial();
      if (initial && this.phase() === 'idle') this.show(initial, 'accepted');
    });
    effect(() => {
      const video = this.video()?.nativeElement;
      const stream = this.live();
      if (video && stream) void this.attach(video, stream);
    });
    afterNextRender(() => {
      const stage = this.stage()?.nativeElement;
      if (stage && typeof ResizeObserver !== 'undefined') {
        this.observer = new ResizeObserver(() => this.layout());
        this.observer.observe(stage);
      }
    });
  }

  /** Where the guide sits inside the stage; the overlay and the crop both read this one rectangle. */
  private layout(): void {
    const stage = this.stage()?.nativeElement;
    if (!stage) return;
    const { width: sw, height: sh } = stage.getBoundingClientRect();
    if (!sw || !sh) return;
    if (this.isFace()) {
      const h = Math.min(sh * 0.82, (sw * 0.82) / FACE_RATIO);
      const w = h * FACE_RATIO;
      this.frame.set({ x: (sw - w) / 2, y: (sh - h) / 2, w, h });
    } else {
      const w = Math.min(sw * 0.88, sh * 0.88 * CARD_RATIO);
      const h = w / CARD_RATIO;
      this.frame.set({ x: (sw - w) / 2, y: (sh - h) / 2, w, h });
    }
  }

  protected frameStyle(): Record<string, string> {
    const f = this.frame();
    return f ? { left: `${f.x}px`, top: `${f.y}px`, width: `${f.w}px`, height: `${f.h}px` } : { display: 'none' };
  }

  protected async start(deviceId?: string): Promise<void> {
    if (this.starting()) return;
    this.starting.set(true);
    this.problem.set(null);
    this.stopStream();
    this.revoke();
    this.warnings.set([]);
    if (!navigator.mediaDevices?.getUserMedia) {
      this.problem.set(translate(window.isSecureContext ? 'adm.cam.unsupported' : 'adm.cam.insecure'));
      this.starting.set(false);
      return;
    }
    try {
      const video: MediaTrackConstraints = deviceId
        ? { deviceId: { exact: deviceId }, width: { ideal: 1920 }, height: { ideal: 1080 } }
        : { facingMode: { ideal: this.facingMode() }, width: { ideal: 1920 }, height: { ideal: 1080 } };
      this.stream = await navigator.mediaDevices.getUserMedia({ video, audio: false });
    } catch (err) {
      const name = (err as DOMException)?.name;
      this.problem.set(
        translate(
          name === 'NotAllowedError' || name === 'SecurityError'
            ? 'adm.cam.denied'
            : name === 'NotFoundError' || name === 'OverconstrainedError'
              ? 'adm.cam.notFound'
              : 'adm.cam.failed',
        ),
      );
      this.phase.set('idle');
      this.starting.set(false);
      return;
    }
    this.phase.set('live');
    this.starting.set(false);
    this.live.set(this.stream);
    try {
      const all = (await navigator.mediaDevices.enumerateDevices()).filter((d) => d.kind === 'videoinput');
      this.cameras.set(all);
      const current = this.stream?.getVideoTracks()[0]?.getSettings().deviceId;
      this.deviceIndex = Math.max(0, all.findIndex((d) => d.deviceId === current));
    } catch {
      this.cameras.set([]);
    }
  }

  private async attach(video: HTMLVideoElement, stream: MediaStream): Promise<void> {
    video.srcObject = stream;
    try {
      await video.play();
    } catch {
      /* autoplay is allowed for muted inline video; a rejected play() only delays the first frame */
    }
    this.layout();
    this.status.set(translate('adm.cam.ready'));
    this.shutter()?.nativeElement.focus();
    this.startSampling(video);
  }

  /** Samples the live feed inside the guide every `SAMPLE_INTERVAL_MS` to light the guide up green
   * once it is steadily well-lit and in focus. A hint, not document detection: see the class docstring. */
  private startSampling(video: HTMLVideoElement): void {
    this.stopSampling();
    this.readyStreak = 0;
    this.sampleTimer = setInterval(() => {
      const f = this.frame();
      const stage = this.stage()?.nativeElement;
      if (!f || !stage || !video.videoWidth) return;
      const crop = this.cropFor(video, f, stage.getBoundingClientRect());
      const h = Math.max(8, Math.round((crop.sh / crop.sw) * SAMPLE_W));
      if (!this.sampleCanvas) this.sampleCanvas = document.createElement('canvas');
      const canvas = this.sampleCanvas;
      canvas.width = SAMPLE_W;
      canvas.height = h;
      const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
      ctx.drawImage(video, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, SAMPLE_W, h);
      const good = isLegible(measure(toGray(ctx, SAMPLE_W, h), SAMPLE_W, h));
      this.readyStreak = good ? this.readyStreak + 1 : 0;
      this.ready.set(this.readyStreak >= READY_STREAK);
    }, SAMPLE_INTERVAL_MS);
  }

  private stopSampling(): void {
    if (this.sampleTimer !== null) clearInterval(this.sampleTimer);
    this.sampleTimer = null;
    this.ready.set(false);
    this.readyStreak = 0;
  }

  /** Maps the on-screen guide rectangle back to native video pixel coordinates (object-fit: cover). */
  private cropFor(video: HTMLVideoElement, f: Frame, stage: DOMRect): { sx: number; sy: number; sw: number; sh: number } {
    const scale = Math.max(stage.width / video.videoWidth, stage.height / video.videoHeight);
    const offX = (stage.width - video.videoWidth * scale) / 2;
    const offY = (stage.height - video.videoHeight * scale) / 2;
    let sx = (f.x - offX) / scale;
    const sy = (f.y - offY) / scale;
    const sw = f.w / scale;
    const sh = f.h / scale;
    if (this.isFace()) sx = video.videoWidth - sx - sw;
    return { sx, sy, sw, sh };
  }

  protected switchCamera(): void {
    const list = this.cameras();
    if (list.length < 2) return;
    this.deviceIndex = (this.deviceIndex + 1) % list.length;
    void this.start(list[this.deviceIndex].deviceId);
  }

  protected async take(): Promise<void> {
    const video = this.video()?.nativeElement;
    const f = this.frame();
    if (!video || !f || !video.videoWidth) return;
    this.flash.set(true);
    setTimeout(() => this.flash.set(false), 260);
    // The video fills the stage with object-fit: cover; map the guide rectangle back to video pixels.
    // The face preview is mirrored; the saved photo is not, so the crop is taken from the mirrored side.
    const crop = this.cropFor(video, f, this.stage()!.nativeElement.getBoundingClientRect());
    await this.finish(video, crop);
  }

  private async finish(source: CanvasImageSource, crop: { sx: number; sy: number; sw: number; sh: number }): Promise<void> {
    const ratio = Math.min(1, MAX_SIDE / Math.max(crop.sw, crop.sh));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(crop.sw * ratio));
    canvas.height = Math.max(1, Math.round(crop.sh * ratio));
    canvas.getContext('2d')!.drawImage(source, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, 'image/jpeg', JPEG_QUALITY));
    if (!blob) {
      this.problem.set(translate('adm.cam.failed'));
      return;
    }
    this.warnings.set(this.inspect(canvas));
    this.stopStream();
    this.pending = blob;
    this.revoke();
    this.previewUrl.set(URL.createObjectURL(blob));
    this.phase.set('review');
    this.status.set(translate('adm.cam.taken'));
  }

  /** Mean brightness and a Laplacian-variance sharpness estimate on a small grayscale copy. */
  private inspect(canvas: HTMLCanvasElement): string[] {
    const w = SAMPLE_W;
    const h = Math.max(8, Math.round((canvas.height / canvas.width) * w));
    const small = document.createElement('canvas');
    small.width = w;
    small.height = h;
    const ctx = small.getContext('2d')!;
    ctx.drawImage(canvas, 0, 0, w, h);
    const { mean, variance } = measure(toGray(ctx, w, h), w, h);
    const out: string[] = [];
    if (mean < 55) out.push(translate('adm.cam.dark'));
    else if (mean > 225) out.push(translate('adm.cam.bright'));
    if (variance < 25) out.push(translate('adm.cam.blurry'));
    return out;
  }

  protected accept(): void {
    const blob = this.pending;
    if (!blob) return;
    const file = new File([blob], `${this.isFace() ? 'rostro' : 'documento'}.jpg`, { type: 'image/jpeg' });
    this.file.set(file);
    this.phase.set('accepted');
    this.status.set(translate('adm.cam.accepted'));
    this.captured.emit(file);
  }

  protected retake(): void {
    this.pending = null;
    this.file.set(null);
    this.captured.emit(null);
    void this.start();
  }

  /** The fallback path: an image picked from the gallery or taken with the phone's own camera app. */
  protected async picked(event: Event): Promise<void> {
    const input = event.target as HTMLInputElement;
    const chosen = input.files?.[0];
    input.value = '';
    if (!chosen) return;
    this.stopStream();
    try {
      const bitmap = await createImageBitmap(chosen);
      await this.finish(bitmap, { sx: 0, sy: 0, sw: bitmap.width, sh: bitmap.height });
      bitmap.close();
    } catch {
      this.problem.set(translate('adm.cam.badFile'));
    }
  }

  protected cancel(): void {
    this.stopStream();
    this.phase.set('idle');
    this.status.set(translate('adm.cam.off'));
  }

  private show(file: File, phase: Phase): void {
    this.revoke();
    this.file.set(file);
    this.previewUrl.set(URL.createObjectURL(file));
    this.phase.set(phase);
  }

  private stopStream(): void {
    this.stopSampling();
    this.stream?.getTracks().forEach((t) => t.stop());
    this.stream = null;
    this.live.set(null);
    const video = this.video()?.nativeElement;
    if (video) video.srcObject = null;
  }

  private revoke(): void {
    const url = this.previewUrl();
    if (url) URL.revokeObjectURL(url);
    this.previewUrl.set(null);
  }
}
