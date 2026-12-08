import { Injectable, InjectionToken, inject, signal } from '@angular/core';
import { ARTIFACTS_BASE_URL, ArtifactsService, FIXTURE_MODEL_ID } from './artifacts.service';

export type ModelSource = { kind: 'hub'; id: string } | { kind: 'local'; path: string };
export const MODEL_SOURCE = new InjectionToken<() => Promise<ModelSource>>('MODEL_SOURCE', {
  providedIn: 'root',
  factory: () => {
    const artifacts = inject(ArtifactsService);
    const base = inject(ARTIFACTS_BASE_URL);
    return async () => {
      const manifest = await artifacts.loadManifest();
      if (manifest.model_id === FIXTURE_MODEL_ID) {
        return { kind: 'hub', id: 'Xenova/multilingual-e5-small' };
      }
      const { hub } = await artifacts.loadModelSource();
      if (hub) return { kind: 'hub', id: hub };
      const directory = new URL(base, document.baseURI);
      // Transformers.js only probes local tokenizer metadata for relative URL paths.
      return { kind: 'local', path: new URL('model', directory).pathname };
    };
  },
});

type WorkerReply =
  | { type: 'progress'; value: number }
  | { type: 'ready' }
  | { type: 'result'; id: number; vectors: Float32Array[] }
  | { type: 'error'; id?: number; message: string };

@Injectable({ providedIn: 'root' })
export class EmbedderService {
  readonly status = signal<'idle' | 'loading' | 'ready' | 'error'>('idle');
  readonly progress = signal(0);
  private readonly source = inject(MODEL_SOURCE);
  private worker?: Worker;
  private loading?: Promise<void>;
  private nextId = 0;
  private readonly pending = new Map<number, { resolve: (value: Float32Array[]) => void; reject: (reason: Error) => void }>();

  load(): Promise<void> {
    if (this.status() === 'ready') return Promise.resolve();
    if (this.loading) return this.loading;
    this.status.set('loading');
    this.progress.set(0);
    this.loading = this.startWorker().catch((error: unknown) => {
      this.worker?.terminate();
      this.worker = undefined;
      this.loading = undefined;
      this.status.set('error');
      throw error;
    });
    return this.loading;
  }

  private async startWorker(): Promise<void> {
    const source = await this.source();
    const worker = new Worker(new URL('./embedder.worker', import.meta.url), { type: 'module' });
    this.worker = worker;
    return new Promise<void>((resolve, reject) => {
      worker.onmessage = ({ data }: MessageEvent<WorkerReply>) => {
        if (data.type === 'progress') this.progress.set(Math.max(0, Math.min(1, data.value)));
        if (data.type === 'ready') { this.status.set('ready'); this.progress.set(1); resolve(); }
        if (data.type === 'result') {
          this.pending.get(data.id)?.resolve(data.vectors);
          this.pending.delete(data.id);
        }
        if (data.type === 'error') {
          const error = new Error(data.message);
          if (data.id === undefined) { reject(error); }
          else { this.pending.get(data.id)?.reject(error); this.pending.delete(data.id); }
        }
      };
      worker.onerror = () => { this.status.set('error'); reject(new Error('Model worker failed')); };
      worker.postMessage({
        type: 'load',
        source,
        runtimeBase: new URL('assets/ort/', document.baseURI).href,
      });
    });
  }

  async embed(texts: string[]): Promise<Float32Array[]> {
    await this.load();
    const id = ++this.nextId;
    return new Promise<Float32Array[]>((resolve, reject) => {
      this.pending.set(id, { resolve, reject });
      this.worker!.postMessage({ type: 'embed', id, texts });
    });
  }
}
