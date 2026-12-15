import { Component, inject, signal } from '@angular/core';
import { QuestionBankService } from '../core/question-bank.service';
import { RouterLink } from '@angular/router';
import { IonCard } from '@ionic/angular/ion-card';
import { IonCardContent } from '@ionic/angular/ion-card-content';
import { IonCardHeader } from '@ionic/angular/ion-card-header';
import { IonCardTitle } from '@ionic/angular/ion-card-title';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ArtifactsService } from '../core/artifacts.service';
import { OptionLetter, Question } from '../core/contracts';
import { MathTextComponent } from '../shared/math-text.component';

@Component({
  selector: 'app-home',
  imports: [
    IonHeader, IonToolbar, IonTitle, IonContent, IonCard, IonCardHeader, IonCardTitle, IonCardContent,
    RouterLink, MathTextComponent,
  ],
  template: `
    <ion-header>
      <ion-toolbar><ion-title>Mapa de errores</ion-title></ion-toolbar>
    </ion-header>
    <ion-content>
      <main class="page-shell">
        <h1>Mapa de errores</h1>
        <div class="card-grid">
          <ion-card class="home-link" routerLink="/practicar" button>
            <ion-card-header><ion-card-title>Practicar</ion-card-title></ion-card-header>
            <ion-card-content>Responde preguntas y descubre qué errores se repiten.</ion-card-content>
          </ion-card>
          <ion-card class="home-link" routerLink="/diagnosticar" button>
            <ion-card-header><ion-card-title>Diagnosticar una pregunta</ion-card-title></ion-card-header>
            <ion-card-content>Para profesores: explora qué errores podrían explicar cada distractor.</ion-card-content>
          </ion-card>
        </div>
        <nav class="actions" aria-label="Más herramientas">
          <a routerLink="/practicar/progreso">Mi progreso</a>
          <a routerLink="/validar">Etiquetado docente</a>
        </nav>
        @if (question(); as q) {
          <ion-card class="panel">
            <h2>Pregunta de ejemplo</h2>
            <p><app-math-text [text]="q.stem" /></p>
            <p class="hint">Elige una alternativa para ver qué error podría haber detrás.</p>
            <ul class="example-options">
              @for (letter of letters; track letter) {
                <li>
                  <button type="button" class="option" [class.chosen]="chosen() === letter"
                          [attr.aria-pressed]="chosen() === letter" (click)="choose(letter)">
                    <span class="letter-badge">{{ letter }}</span> <app-math-text [text]="q.options[letter]" />
                  </button>
                </li>
              }
            </ul>
            @if (chosen(); as c) {
              <div class="feedback" role="status">
                @if (c === q.answer) {
                  <p><strong>Correcto.</strong></p>
                } @else {
                  <p><strong>Incorrecto.</strong>
                    @if (errorName(); as name) { {{ errorSource() === 'gold' ? 'Error aplicado por la plantilla' : 'Posible error (hipótesis del modelo)' }}: {{ name }}. } @else { Esta alternativa no tiene una etiqueta del catálogo. }
                  </p>
                }
                @if (q.solution) { <p><app-math-text [text]="q.solution" /></p> }
                <p><a routerLink="/practicar">Practica más preguntas como esta</a></p>
              </div>
            }
          </ion-card>
        }
        <p><a routerLink="/acerca">Acerca de</a></p>
      </main>
    </ion-content>
  `,
  styles: `
    ion-card.home-link { border-block-start: 3px solid var(--ion-color-primary); }
    ion-card-title { color: var(--ion-color-secondary); font-size: 1.25rem; font-weight: 700; }
    ion-card-content { font-size: 1rem; }
    .example-options { display: grid; gap: .5rem; margin: 0; padding: 0; list-style: none; }
    .example-options li { display: flex; align-items: baseline; gap: .65rem; min-inline-size: 0; }
    .example-options app-math-text { min-inline-size: 0; overflow: auto hidden; }
    .hint { margin-block: 0 .75rem; color: var(--ion-color-medium-shade); }
    .option { display: flex; align-items: baseline; gap: .65rem; inline-size: 100%; padding: .4rem .5rem;
      border: 1px solid transparent; border-radius: 8px; background: transparent; color: inherit; font: inherit; text-align: start; cursor: pointer; }
    .option:hover, .option:focus-visible { border-color: var(--ion-color-primary); }
    .option.chosen { border-color: var(--ion-color-primary); background: rgba(var(--ion-color-primary-rgb), .12); }
    .feedback { margin-block-start: 1rem; padding: .75rem 1rem; border-radius: 8px; background: var(--ion-color-light); }
    .feedback p { margin: .25rem 0; }
  `,
})
export class HomePage {
  protected readonly letters: OptionLetter[] = ['A', 'B', 'C', 'D'];
  protected readonly question = signal<Question | undefined>(undefined);
  protected readonly chosen = signal<OptionLetter | undefined>(undefined);
  protected readonly errorName = signal<string | undefined>(undefined);
  protected readonly errorSource = signal<string | undefined>(undefined);
  private readonly artifacts = inject(ArtifactsService);

  protected async choose(letter: OptionLetter): Promise<void> {
    this.chosen.set(letter);
    this.errorName.set(undefined);
    const top = [...(this.question()?.tags[letter] ?? [])].sort((a, b) => b.score - a.score)[0];
    if (!top) return;
    const catalog = await this.artifacts.loadCatalog().catch(() => undefined);
    if (this.chosen() === letter) {
      this.errorName.set(catalog?.items.find((item) => item.id === top.error)?.name);
      this.errorSource.set(top.source);
    }
  }

  constructor() {
    const { questions } = inject(QuestionBankService).bank();
    this.question.set(questions[Math.floor(Math.random() * questions.length)]);
  }
}
