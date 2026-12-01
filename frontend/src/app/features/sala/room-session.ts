import { signal } from '@angular/core';
import { LocalMedia } from './local-media';

export interface PeerState {
  id: string;
  name: string;
  role: 'host' | 'student' | 'guest';
  mic: boolean;
  cam: boolean;
  hand: boolean;
  sharing: boolean;
}
export interface Participant extends PeerState {
  stream: MediaStream;
}
export interface ChatLine {
  from: string;
  name: string;
  text: string;
  at: string;
  mine: boolean;
}
export type SessionStatus = 'connecting' | 'live' | 'reconnecting' | 'ended' | 'closed' | 'full' | 'denied';
export type Notice = 'joined' | 'left' | 'hand';

interface Link {
  pc: RTCPeerConnection;
  audio: RTCRtpSender | null;
  video: RTCRtpSender | null;
  pendingIce: RTCIceCandidateInit[];
  remoteSet: boolean;
  offerer: boolean;
}

/**
 * One call: a WebSocket to UniHub's signaling endpoint plus a full mesh of WebRTC connections (one per other person).
 * Audio and video go browser to browser; the server only relays the handshake and the chat.
 *
 * shortcut: a mesh uploads your video once per participant, so it is comfortable up to ~8 cameras (the API caps
 * ROOM_MAX_PEERS). A class of 30+ needs an SFU (LiveKit/mediasoup) behind the same screen.
 */
export class RoomSession {
  readonly status = signal<SessionStatus>('connecting');
  readonly me = signal<PeerState | null>(null);
  readonly peers = signal<Participant[]>([]);
  readonly chat = signal<ChatLine[]>([]);
  readonly hand = signal(false);
  onNotice: (kind: Notice, name: string) => void = () => {};
  onChat: (line: ChatLine) => void = () => {};

  private ws: WebSocket | null = null;
  private readonly links = new Map<string, Link>();
  private readonly streams = new Map<string, MediaStream>();
  private iceServers: RTCIceServer[] = [];
  private retried = false;
  private leaving = false;
  private pingTimer: ReturnType<typeof setInterval> | null = null;

  constructor(
    private readonly url: string,
    private readonly media: LocalMedia,
  ) {
    media.onChange = () => this.sync();
  }

  connect(): void {
    const ws = new WebSocket(this.url);
    this.ws = ws;
    ws.onmessage = (event) => void this.receive(JSON.parse(event.data as string)).catch(() => {});
    ws.onopen = () => (this.pingTimer = setInterval(() => this.send({ type: 'ping' }), 25_000));
    ws.onclose = (event) => this.closed(ws, event.code);
  }

  leave(): void {
    this.leaving = true;
    this.teardown();
    this.ws?.close(1000);
    this.ws = null;
  }

  sendChat(text: string): void {
    if (text.trim()) this.send({ type: 'chat', text: text.trim() });
  }

  toggleHand(): void {
    this.hand.update((v) => !v);
    this.sync();
  }

  /** Host only: closes the room for everybody. */
  end(): void {
    this.send({ type: 'end' });
  }

  private send(message: object): void {
    if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify(message));
  }

  /** Pushes my tracks into every connection (no renegotiation: the senders already exist) and tells the others my state. */
  private sync(): void {
    for (const link of this.links.values()) this.attachTracks(link);
    this.send({ type: 'state', mic: this.media.micOn(), cam: this.media.camOn(), hand: this.hand(), sharing: this.media.sharing() });
    this.me.update((me) =>
      me && { ...me, mic: this.media.micOn(), cam: this.media.camOn(), hand: this.hand(), sharing: this.media.sharing() },
    );
  }

  private attachTracks(link: Link): void {
    void link.audio?.replaceTrack(this.media.mic).catch(() => {});
    void link.video?.replaceTrack(this.media.video).catch(() => {});
  }

  private closed(ws: WebSocket, code: number): void {
    if (ws !== this.ws || this.leaving) return;
    this.stopPing();
    const status = this.status();
    if (status === 'ended') return;
    if (code === 4409) return this.finish('full');
    if (code === 4401 || code === 4403) return this.finish('denied');
    if (this.retried) return this.finish('closed');
    this.retried = true;
    this.teardown();
    this.status.set('reconnecting');
    setTimeout(() => !this.leaving && this.connect(), 1500);
  }

  private finish(status: SessionStatus): void {
    this.teardown();
    this.status.set(status);
  }

  private stopPing(): void {
    if (this.pingTimer) clearInterval(this.pingTimer);
    this.pingTimer = null;
  }

  private teardown(): void {
    this.stopPing();
    for (const link of this.links.values()) link.pc.close();
    this.links.clear();
    this.streams.clear();
    this.peers.set([]);
  }

  private async receive(msg: any): Promise<void> {
    switch (msg.type) {
      case 'welcome': {
        this.retried = false;
        this.iceServers = msg.iceServers ?? [];
        this.me.set(msg.you);
        this.peers.set((msg.peers as PeerState[]).map((p) => ({ ...p, stream: this.streamFor(p.id) })));
        this.status.set('live');
        this.sync();
        // The newcomer always makes the offers, so two people never offer to each other at once.
        for (const peer of msg.peers as PeerState[]) await this.call(peer.id);
        break;
      }
      case 'peer-joined':
        this.peers.update((list) => [...list, { ...msg.peer, stream: this.streamFor(msg.peer.id) }]);
        this.onNotice('joined', msg.peer.name);
        break;
      case 'peer-left': {
        const gone = this.peers().find((p) => p.id === msg.id);
        this.links.get(msg.id)?.pc.close();
        this.links.delete(msg.id);
        this.streams.delete(msg.id);
        this.peers.update((list) => list.filter((p) => p.id !== msg.id));
        if (gone) this.onNotice('left', gone.name);
        break;
      }
      case 'signal':
        await this.signal(msg.from, msg.data);
        break;
      case 'state': {
        const before = this.peers().find((p) => p.id === msg.id);
        this.peers.update((list) =>
          list.map((p) => (p.id === msg.id ? { ...p, mic: msg.mic, cam: msg.cam, hand: msg.hand, sharing: msg.sharing } : p)),
        );
        if (before && !before.hand && msg.hand) this.onNotice('hand', before.name);
        break;
      }
      case 'chat': {
        const line: ChatLine = { from: msg.from, name: msg.name, text: msg.text, at: msg.at, mine: msg.from === this.me()?.id };
        this.chat.update((list) => [...list, line]);
        this.onChat(line);
        break;
      }
      case 'ended':
        this.finish('ended');
        this.ws?.close(1000);
        break;
    }
  }

  private streamFor(id: string): MediaStream {
    let stream = this.streams.get(id);
    if (!stream) this.streams.set(id, (stream = new MediaStream()));
    return stream;
  }

  private link(id: string, offerer: boolean): Link {
    const existing = this.links.get(id);
    if (existing) return existing;
    const pc = new RTCPeerConnection({ iceServers: this.iceServers });
    const link: Link = { pc, audio: null, video: null, pendingIce: [], remoteSet: false, offerer };
    if (offerer) {
      // Fixed sendrecv slots for audio and video: mic, camera and screen are swapped in later with replaceTrack.
      link.audio = pc.addTransceiver('audio', { direction: 'sendrecv' }).sender;
      link.video = pc.addTransceiver('video', { direction: 'sendrecv' }).sender;
      this.attachTracks(link);
    }
    pc.onicecandidate = (e) => e.candidate && this.send({ type: 'signal', to: id, data: { candidate: e.candidate.toJSON() } });
    pc.ontrack = (e) => {
      const stream = this.streamFor(id);
      if (!stream.getTracks().includes(e.track)) stream.addTrack(e.track);
    };
    pc.onconnectionstatechange = () => {
      if (pc.connectionState === 'failed' && link.offerer) void this.call(id, true);
    };
    this.links.set(id, link);
    return link;
  }

  private async call(id: string, iceRestart = false): Promise<void> {
    const { pc } = this.link(id, true);
    await pc.setLocalDescription(await pc.createOffer({ iceRestart }));
    this.send({ type: 'signal', to: id, data: { sdp: pc.localDescription!.toJSON() } });
  }

  private async signal(from: string, data: { sdp?: RTCSessionDescriptionInit; candidate?: RTCIceCandidateInit }): Promise<void> {
    const link = this.link(from, false);
    const { pc } = link;
    if (data.sdp) {
      await pc.setRemoteDescription(data.sdp);
      if (data.sdp.type === 'offer') {
        for (const t of pc.getTransceivers()) {
          t.direction = 'sendrecv';
          if (t.receiver.track.kind === 'audio') link.audio = t.sender;
          else link.video = t.sender;
        }
        this.attachTracks(link);
        await pc.setLocalDescription(await pc.createAnswer());
        this.send({ type: 'signal', to: from, data: { sdp: pc.localDescription!.toJSON() } });
      }
      link.remoteSet = true;
      for (const candidate of link.pendingIce.splice(0)) await pc.addIceCandidate(candidate).catch(() => {});
    } else if (data.candidate) {
      if (link.remoteSet) await pc.addIceCandidate(data.candidate).catch(() => {});
      else link.pendingIce.push(data.candidate);
    }
  }
}
