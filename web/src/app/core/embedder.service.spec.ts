import { readFileSync } from 'node:fs';
import { TestBed } from '@angular/core/testing';
import { ARTIFACTS_BASE_URL } from './artifacts.service';
import { EmbedderService } from './embedder.service';

const fixtureManifest = readFileSync('../contracts/fixtures/manifest.json', 'utf8');

describe('EmbedderService', () => {
  const postMessage = vi.fn();

  beforeEach(() => {
    postMessage.mockClear();
    TestBed.configureTestingModule({
      providers: [{ provide: ARTIFACTS_BASE_URL, useValue: '/demo/assets/artifacts/' }],
    });
    vi.stubGlobal('Worker', class {
      onmessage?: (event: MessageEvent) => void;

      postMessage(message: unknown): void {
        postMessage(message);
        queueMicrotask(() => this.onmessage?.(new MessageEvent('message', { data: { type: 'ready' } })));
      }
    });
  });

  afterEach(() => vi.unstubAllGlobals());

  it('uses the Hub model with the fixture manifest', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(fixtureManifest)));

    await TestBed.inject(EmbedderService).load();

    expect(postMessage).toHaveBeenCalledWith({
      type: 'load', source: { kind: 'hub', id: 'Xenova/multilingual-e5-small' },
    });
  });

  it.each(['eedi', 'libre'])('loads the served model with a real %s manifest', async (variant) => {
    const manifest = { ...JSON.parse(fixtureManifest), model_id: 'local-checkpoint', variant };
    vi.stubGlobal('fetch', vi.fn(async () => Response.json(manifest)));

    await TestBed.inject(EmbedderService).load();

    expect(postMessage).toHaveBeenCalledWith({
      type: 'load',
      source: { kind: 'local', path: '/demo/assets/artifacts/model' },
    });
  });
});
