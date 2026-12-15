import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/ion-button';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ArtifactsService } from '../core/artifacts.service';
import { Catalog, OptionLetter } from '../core/contracts';
import { MathTextComponent } from '../shared/math-text.component';
import {
  Judgment, LETTERS, ReviewedQuestion, TeacherQuestion, buildTeacherLabels, serializeTeacherReviews, teacherQuestionId,
} from './teacher-labels';
import { TeacherReviewStore } from './teacher-review.store';

function blankOptions(): Record<OptionLetter, string> {
  return { A: '', B: '', C: '', D: '' };
}

function blankJudgments(): Record<OptionLetter, Judgment> {
  const create = (): Judgment => ({ category: '', primary: '', secondary: '' });
  return { A: create(), B: create(), C: create(), D: create() };
}

function searchable(value: string): string {
  return value.toLocaleLowerCase('es').normalize('NFD').replace(/\p{Diacritic}/gu, '');
}

@Component({
  selector: 'app-teacher-validation',
  imports: [FormsModule, IonButton, IonCard, IonContent, IonHeader, IonTitle, IonToolbar, MathTextComponent, RouterLink],
  templateUrl: './validation.page.html',
  styleUrl: './validation.page.scss',
})
export class ValidationPage {
  private readonly artifacts = inject(ArtifactsService);
  private readonly store = inject(TeacherReviewStore);
  private readonly catalog = signal<Catalog | null>(null);
  private readonly catalogItems = computed(() =>
    (this.catalog()?.items ?? []).slice().sort((a, b) => a.name.localeCompare(b.name, 'es')),
  );
  protected readonly search = signal('');
  private readonly results = computed(() => {
    const query = searchable(this.search().trim());
    return this.catalogItems().filter((item) => searchable(`${item.id} ${item.name} ${item.topic}`).includes(query));
  });
  protected readonly descriptions = computed(() => new Map(this.catalogItems().map(({ id, description }) => [id, description])));
  protected readonly letters = LETTERS;
  protected readonly catalogState = signal<'loading' | 'ready' | 'unavailable'>('loading');
  protected readonly error = signal('');
  protected readonly status = signal('');
  protected readonly saved = signal<ReviewedQuestion[]>([]);
  protected readonly pendingRemoval = signal('');
  protected readonly reviewing = signal<TeacherQuestion | null>(null);
  protected readonly distractors = computed(() => LETTERS.filter((letter) => letter !== this.reviewing()?.answer));
  protected readonly saving = signal(false);
  protected stem = '';
  protected options = blankOptions();
  protected answer: OptionLetter | '' = '';
  protected judgments = blankJudgments();

  ionViewWillEnter(): void {
    try {
      this.saved.set(this.store.list());
    } catch {
      this.error.set('El navegador no pudo leer las revisiones guardadas.');
    }
    if (!this.catalog()) void this.loadCatalog();
  }

  protected async loadCatalog(): Promise<void> {
    this.catalogState.set('loading');
    try {
      this.catalog.set(await this.artifacts.loadCatalog());
      this.catalogState.set('ready');
    } catch {
      this.catalogState.set('unavailable');
    }
  }

  protected review(): void {
    this.error.set('');
    this.status.set('');
    const stem = this.stem.trim();
    const options = { A: this.options.A.trim(), B: this.options.B.trim(), C: this.options.C.trim(), D: this.options.D.trim() };
    if (!stem || Object.values(options).some((option) => !option) || !this.answer) {
      this.error.set('Completa el enunciado y las cuatro alternativas y elige la correcta.');
      return;
    }
    if (new Set(Object.values(options)).size !== LETTERS.length) {
      this.error.set('Las alternativas deben ser distintas.');
      return;
    }
    this.reviewing.set({ stem, options, answer: this.answer });
    this.status.set('Pregunta lista para etiquetar.');
  }

  protected edit(): void {
    this.reviewing.set(null);
    this.judgments = blankJudgments();
    this.search.set('');
    this.error.set('');
    this.status.set('Puedes editar la pregunta. Se reiniciaron los juicios sin guardar.');
  }

  protected catalogChoices(judgment: Judgment) {
    const matched = this.results();
    const chosen = [judgment.primary, judgment.secondary].filter(Boolean);
    if (!chosen.length || !this.search().trim()) return matched;
    const matchIds = new Set(matched.map(({ id }) => id));
    return [...matched, ...this.catalogItems().filter(({ id }) => chosen.includes(id) && !matchIds.has(id))];
  }

  protected async save(question: TeacherQuestion): Promise<void> {
    if (this.saving() || this.catalogState() !== 'ready') return;
    this.error.set('');
    this.status.set('');
    const labels = buildTeacherLabels(question.answer, this.judgments, new Set(this.descriptions().keys()));
    if (!labels) {
      this.error.set('Completa los tres juicios. Si eliges un error del catálogo, selecciona uno principal y, si procede, un segundo distinto.');
      return;
    }
    this.saving.set(true);
    try {
      const id = await teacherQuestionId(question);
      const updated = this.store.add({ ...question, id, labels });
      if (!updated) {
        this.error.set('Esta pregunta ya está guardada. Para volver a etiquetarla, elimina la revisión anterior.');
        return;
      }
      this.saved.set(updated);
      this.edit();
      this.stem = '';
      this.options = blankOptions();
      this.answer = '';
      this.status.set('Revisión guardada en este navegador.');
    } catch {
      this.error.set('No se pudo guardar la revisión. Comprueba el almacenamiento del navegador y que la página esté en HTTPS o localhost.');
    } finally {
      this.saving.set(false);
    }
  }

  protected remove(id: string): void {
    this.error.set('');
    this.status.set('');
    try {
      this.saved.set(this.store.remove(id));
      this.pendingRemoval.set('');
      this.status.set('Revisión eliminada de este navegador.');
    } catch {
      this.error.set('El navegador no pudo eliminar la revisión.');
    }
  }

  protected download(): void {
    const blob = new Blob([serializeTeacherReviews(this.saved())], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'etiquetas-docentes.json';
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}
