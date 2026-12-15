import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { IonBackButton } from '@ionic/angular/ion-back-button';
import { IonButton } from '@ionic/angular/ion-button';
import { IonButtons } from '@ionic/angular/ion-buttons';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonInput } from '@ionic/angular/ion-input';
import { IonItem } from '@ionic/angular/ion-item';
import { IonList } from '@ionic/angular/ion-list';
import { IonRadio } from '@ionic/angular/ion-radio';
import { IonRadioGroup } from '@ionic/angular/ion-radio-group';
import { IonTextarea } from '@ionic/angular/ion-textarea';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ArtifactsService, FIXTURE_MODEL_ID } from '../core/artifacts.service';
import { ApiService } from '../core/api.service';
import { Bank, Catalog, CatalogItem, Manifest, OptionLetter, Question, Tag } from '../core/contracts';
import { EmbedderService } from '../core/embedder.service';
import { formatPassage, formatQuery } from '../core/format';
import { diagnose, rankCatalog } from '../core/ranker';
import { MathTextComponent } from '../shared/math-text.component';

interface ResultError { item: CatalogItem; score: number; exercise: string }
interface DistractorResult { letter: OptionLetter; wrong: string; errors: ResultError[]; count: number | null }
const LETTERS: OptionLetter[] = ['A', 'B', 'C', 'D'];

@Component({
  selector: 'app-diagnosticar',
  imports: [
    FormsModule, IonBackButton, IonButton, IonButtons, IonCard, IonContent, IonHeader, IonInput,
    IonItem, IonList, IonRadio, IonRadioGroup, IonTextarea, IonTitle, IonToolbar, MathTextComponent, RouterLink,
  ],
  templateUrl: './diagnosticar.page.html',
  styleUrl: './diagnosticar.page.scss',
})
export class DiagnosticarPage {
  readonly letters = LETTERS;
  readonly api = inject(ApiService);
  readonly embedder = inject(EmbedderService);
  private readonly artifacts = inject(ArtifactsService);
  readonly validationError = signal('');
  readonly apiNotice = signal('');
  readonly busy = signal(false);
  readonly results = signal<DistractorResult[]>([]);
  pasted = '';
  stem = '';
  topic = '';
  options: Record<OptionLetter, string> = { A: '', B: '', C: '', D: '' };
  answer: OptionLetter | null = null;
  counts: Record<OptionLetter, number | null> = { A: null, B: null, C: null, D: null };
  private catalog?: Catalog;
  private manifest?: Manifest;
  private catalogVectors?: Float32Array;

  loadExample(): void {
    this.stem = 'Resuelve la inecuación $-2x > 6$.';
    this.options = { A: '$x < -3$', B: '$x > -3$', C: '$x < 3$', D: '$x > 3$' };
    this.answer = 'A';
    this.topic = 'inecuaciones';
    this.counts = { A: null, B: null, C: null, D: null };
    this.validationError.set('');
    this.apiNotice.set('');
    this.results.set([]);
  }

  async loadModel(): Promise<void> {
    try {
      const manifest = await this.artifacts.loadManifest();
      await Promise.all([
        this.artifacts.loadCatalog(),
        manifest.model_id === FIXTURE_MODEL_ID ? undefined : this.artifacts.loadEmbeddings(),
      ]);
      await this.embedder.load();
    } catch { this.validationError.set('No se pudo cargar el modelo.'); }
  }

  async structure(): Promise<void> {
    try {
      const question = await this.api.structure(this.pasted);
      this.stem = question.stem; this.options = question.options; this.answer = question.answer;
      this.apiNotice.set('Revisa el enunciado, las alternativas y la respuesta correcta.');
    } catch { this.apiNotice.set('No se pudo ordenar la pregunta. Completa el formulario a mano.'); }
  }

  async runDiagnosis(): Promise<void> {
    this.validationError.set(''); this.results.set([]);
    if (!this.stem.trim() || LETTERS.some((letter) => !this.options[letter].trim())) {
      this.validationError.set('Completa el enunciado y las cuatro alternativas.'); return;
    }
    if (new Set(LETTERS.map((letter) => this.options[letter].trim())).size !== 4) {
      this.validationError.set('Las alternativas deben ser distintas.'); return;
    }
    if (!this.answer) { this.validationError.set('Marca la alternativa correcta.'); return; }
    if (this.embedder.status() !== 'ready') { this.validationError.set('Carga el modelo antes de diagnosticar.'); return; }
    this.busy.set(true);
    try {
      const [catalog, manifest] = await Promise.all([this.artifacts.loadCatalog(), this.artifacts.loadManifest()]);
      this.catalog = catalog; this.manifest = manifest;
      if (!this.catalogVectors) {
        if (manifest.model_id === FIXTURE_MODEL_ID) {
          const vectors = await this.embedder.embed(catalog.items.map((item) => formatPassage(item.name)));
          this.catalogVectors = Float32Array.from(vectors.flatMap((vector) => Array.from(vector)));
        } else this.catalogVectors = await this.artifacts.loadEmbeddings();
      }
      const answer = this.answer;
      const distractors = LETTERS.filter((letter) => letter !== answer);
      const queries = await this.embedder.embed(distractors.map((letter) => formatQuery(this.stem, this.options[answer], this.options[letter])));
      const dim = manifest.model_id === FIXTURE_MODEL_ID ? queries[0].length : manifest.dim;
      const results = distractors.map((letter, i): DistractorResult => ({
        letter, wrong: this.options[letter], count: this.counts[letter],
        errors: diagnose(rankCatalog(queries[i], this.catalogVectors!, dim, 3), manifest.threshold).map(({ index, score }) => ({
          item: catalog.items[index], score, exercise: catalog.items[index].activity,
        })),
      }));
      results.sort((a, b) => (b.count ?? -1) - (a.count ?? -1) || LETTERS.indexOf(a.letter) - LETTERS.indexOf(b.letter));
      this.results.set(results);
    } catch {
      this.validationError.set('No se pudo diagnosticar la pregunta. Revisa los artefactos y el modelo.');
    } finally { this.busy.set(false); }
  }

  async requestReinforcement(result: DistractorResult, error: ResultError): Promise<void> {
    try {
      const exercise = await this.api.reinforce({ stem: this.stem, correct: this.options[this.answer!], wrong: result.wrong, error: { id: error.item.id, name: error.item.name } });
      error.exercise = exercise;
      this.results.set([...this.results()]);
    } catch { error.exercise = error.item.activity; this.results.set([...this.results()]); }
  }

  exportBank(): Bank {
    if (!this.answer || !this.results().length) throw new Error('Diagnose before exporting');
    const tags: Question['tags'] = {};
    for (const result of this.results()) {
      tags[result.letter] = result.errors.map(({ item, score }): Tag => ({ error: item.id, score, source: 'model' }));
    }
    return { version: 1, questions: [{ id: crypto.randomUUID(), topic: this.topic.trim() || 'sin-tema', stem: this.stem.trim(), options: { ...this.options }, answer: this.answer, tags }] };
  }

  downloadQuestion(): void {
    const blob = new Blob([JSON.stringify(this.exportBank(), null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url; link.download = 'pregunta.json'; link.click();
    URL.revokeObjectURL(url);
  }
}
