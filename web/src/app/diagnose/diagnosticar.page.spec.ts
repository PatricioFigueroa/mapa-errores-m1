import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { ArtifactsService } from '../core/artifacts.service';
import { ApiService } from '../core/api.service';
import { Catalog, Manifest, OptionLetter } from '../core/contracts';
import { EmbedderService } from '../core/embedder.service';
import { DiagnosticarPage } from './diagnosticar.page';

const letters: OptionLetter[] = ['A', 'B', 'C', 'D'];
const catalog: Catalog = { version: 1, language: 'es', items: [
  { id: 'E001', name: 'Error uno', description: 'Descripción', topic: 'tema', activity: 'Actividad uno' },
  { id: 'E002', name: 'Error dos', description: 'Descripción', topic: 'tema', activity: 'Actividad dos' },
  { id: 'E003', name: 'Error tres', description: 'Descripción', topic: 'tema', activity: 'Actividad tres' },
] };
const manifest: Manifest = { model_id: 'fixture-random-vectors', variant: 'libre', dim: 3, n_catalog: 3, catalog_sha256: 'x', threshold: 0.3, metrics: {}, created: '2026-11-09' };
const vectors = [new Float32Array([1, 0, 0]), new Float32Array([0, 1, 0]), new Float32Array([0, 0, 1])];

async function setup() {
  const embedder = { status: () => 'ready', progress: () => 1, load: vi.fn(async () => undefined), embed: vi.fn(async (texts: string[]) => texts.map((_, i) => vectors[i % 3])) };
  const api = { baseUrl: '', structure: vi.fn(), reinforce: vi.fn(async () => { throw new Error('offline'); }) };
  TestBed.configureTestingModule({ providers: [
    provideRouter([]),
    { provide: ArtifactsService, useValue: { loadCatalog: async () => catalog, loadManifest: async () => manifest } },
    { provide: EmbedderService, useValue: embedder },
    { provide: ApiService, useValue: api },
  ] });
  const fixture = TestBed.createComponent(DiagnosticarPage);
  await fixture.whenStable();
  const page = fixture.componentInstance;
  page.stem = 'Pregunta'; page.options = { A: 'a', B: 'b', C: 'c', D: 'd' }; page.answer = 'B'; page.topic = 'tema';
  return { page, fixture, embedder, api };
}

describe('teacher diagnosis', () => {
  it('loads the example from the button, renders its previews, and clears stale results', async () => {
    const { page, fixture, embedder } = await setup();
    page.counts.A = 12;
    await page.runDiagnosis();
    page.validationError.set('Error anterior');
    fixture.detectChanges();

    const root: HTMLElement = fixture.nativeElement;
    const exampleButton = [...root.querySelectorAll<HTMLElement>('ion-button')]
      .find((button) => button.textContent?.trim() === 'Cargar ejemplo');
    expect(exampleButton).toBeDefined();
    exampleButton!.click();
    await fixture.whenStable();

    expect(page.stem).toBe('Resuelve la inecuación $-2x > 6$.');
    expect(page.options).toEqual({ A: '$x < -3$', B: '$x > -3$', C: '$x < 3$', D: '$x > 3$' });
    expect(page.answer).toBe('A');
    expect(page.topic).toBe('inecuaciones');
    expect(page.counts).toEqual({ A: null, B: null, C: null, D: null });
    expect(page.results()).toEqual([]);
    expect(page.validationError()).toBe('');
    expect(root.querySelectorAll('.math-preview .katex')).toHaveLength(5);
    expect(embedder.load).not.toHaveBeenCalled();
  });

  it('renders display math and retains the stem line breaks in the preview', async () => {
    const { fixture } = await setup();
    const root: HTMLElement = fixture.nativeElement;
    const stem = root.querySelector<HTMLTextAreaElement>('ion-textarea')!;
    stem.value = 'Primera línea\n$$\\frac{1}{2}$$\nÚltima línea';
    stem.dispatchEvent(new CustomEvent('ionInput', { bubbles: true }));
    await fixture.whenStable();
    const preview = root.querySelector('.math-preview app-math-text');
    expect(preview?.querySelector('.katex-display .mfrac')).toBeTruthy();
    expect(preview?.firstChild?.textContent).toBe('Primera línea\n');
    expect(preview?.lastChild?.textContent).toBe('\nÚltima línea');
  });

  it('keeps the alternative fields editable inside the Ionic radio group', async () => {
    const { page, fixture } = await setup();
    fixture.detectChanges();
    await fixture.whenStable();
    const root: HTMLElement = fixture.nativeElement;
    const option = root.querySelector<HTMLInputElement>('.option-field ion-input')!;
    const count = root.querySelector<HTMLInputElement>('.option-card ion-input[type="number"]')!;

    for (const input of [option, count]) {
      expect(input.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))).toBe(true);
    }
    option.value = '$x < 3$';
    option.dispatchEvent(new CustomEvent('ionInput', { bubbles: true }));
    count.value = '12';
    count.dispatchEvent(new CustomEvent('ionInput', { bubbles: true }));
    await fixture.whenStable();
    expect(page.options.A).toBe('$x < 3$');
    expect(page.counts.A).toBe(12);
    expect(root.querySelector('.option-card .math-preview .katex')).toBeTruthy();

    count.value = '';
    count.dispatchEvent(new CustomEvent('ionInput', { bubbles: true }));
    expect(page.counts.A).toBeNull();
  });

  it('shows a score bar on the similarity scale and a neutral notice below the threshold', async () => {
    const { page, fixture, embedder } = await setup();
    page.options.A = '$x < 3$';
    embedder.embed.mockResolvedValueOnce(vectors).mockResolvedValueOnce([
      new Float32Array([0.8, 0.5, -0.3]), new Float32Array([0, 0, 0]), vectors[2],
    ]);
    await page.runDiagnosis();
    await fixture.whenStable();

    const root: HTMLElement = fixture.nativeElement;
    const cards = root.querySelectorAll('[data-distractor]');
    const scores = cards[0].querySelectorAll('meter');
    expect(cards[0].querySelector('.math-preview .katex')).toBeTruthy();
    expect(scores).toHaveLength(2);
    expect(scores[0].value).toBeCloseTo(0.8);
    expect(scores[0].getAttribute('aria-label')).toBe('Similitud');
    expect(scores[0].min).toBe(-1);
    expect(scores[1].value).toBeCloseTo(0.5);
    expect(cards[0].textContent).not.toContain('Error tres');
    expect(cards[1].querySelector('.notice')?.textContent).toBe('Sin diagnóstico claro');
    expect(cards[1].querySelector('meter')).toBeNull();
  });

  it('shows exactly the three distractors after diagnosis', async () => {
    const { page, fixture } = await setup();
    await page.runDiagnosis(); fixture.detectChanges();
    const blocks = fixture.nativeElement.querySelectorAll('[data-distractor]');
    expect([...blocks].map((el: Element) => el.getAttribute('data-distractor'))).toEqual(['A', 'C', 'D']);
  });

  it('sorts displayed distractors by count C 20, A 5, D 0', async () => {
    const { page, fixture } = await setup();
    page.counts = { A: 5, B: null, C: 20, D: 0 };
    await page.runDiagnosis(); fixture.detectChanges();
    expect([...fixture.nativeElement.querySelectorAll('[data-distractor]')].map((el: Element) => el.getAttribute('data-distractor'))).toEqual(['C', 'A', 'D']);
  });

  it('rejects repeated alternatives', async () => {
    const { page, embedder } = await setup();
    page.options.C = 'a';
    await page.runDiagnosis();
    expect(page.validationError()).toMatch(/distintas/i);
    expect(embedder.embed).not.toHaveBeenCalled();
  });

  it('rejects a question without a correct answer', async () => {
    const { page, embedder } = await setup();
    page.answer = null;
    await page.runDiagnosis();
    expect(page.validationError()).toMatch(/correcta/i);
    expect(embedder.embed).not.toHaveBeenCalled();
  });

  it('downloads bank-shaped JSON tagged only for distractors', async () => {
    const { page } = await setup();
    await page.runDiagnosis();
    const bank = page.exportBank();
    expect(bank.version).toBe(1);
    expect(bank.questions).toHaveLength(1);
    const q = bank.questions[0];
    expect(typeof q.id).toBe('string'); expect(q.id.length).toBeGreaterThan(0);
    expect(Object.keys(bank).sort()).toEqual(['questions', 'version']);
    expect(Object.keys(q).sort()).toEqual(['answer', 'id', 'options', 'stem', 'tags', 'topic']);
    expect(q.topic).toBe('tema'); expect(q.stem).toBe('Pregunta'); expect(q.answer).toBe('B');
    expect(Object.keys(q.options).sort()).toEqual(letters);
    for (const letter of letters) expect(typeof q.options[letter]).toBe('string');
    expect(Object.keys(q.tags).sort()).toEqual(['A', 'C', 'D']);
    for (const tags of Object.values(q.tags)) {
      expect(Array.isArray(tags)).toBe(true);
      expect(tags!.length).toBeLessThanOrEqual(3);
      for (const tag of tags ?? []) {
      expect(Object.keys(tag).sort()).toEqual(['error', 'score', 'source']);
      expect(tag.error).toMatch(/^E[0-9]{3}$/);
      expect(typeof tag.score).toBe('number');
      expect(tag.score).toBeGreaterThanOrEqual(manifest.threshold); expect(tag.score).toBeLessThanOrEqual(1);
      expect(tag.source).toBe('model');
      }
    }
  });

  it('keeps the catalog activity when reinforcement fails', async () => {
    const { page, fixture } = await setup();
    await page.runDiagnosis();
    await page.requestReinforcement(page.results()[0], page.results()[0].errors[0]);
    fixture.detectChanges();
    expect(fixture.nativeElement.textContent).toContain('Actividad uno');
  });
});
