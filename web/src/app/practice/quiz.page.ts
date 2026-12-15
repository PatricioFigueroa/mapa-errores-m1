import { Component, computed, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { IonButton } from '@ionic/angular/ion-button';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonRadio } from '@ionic/angular/ion-radio';
import { IonRadioGroup } from '@ionic/angular/ion-radio-group';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ProgressService } from '../core/progress.service';
import { snapshotAnswers } from '../core/progress';
import { OptionLetter } from '../core/contracts';
import { MathTextComponent } from '../shared/math-text.component';
import { PracticeSessionService } from './practice-session.service';

@Component({
  selector: 'app-practice-quiz',
  imports: [IonButton, IonCard, IonContent, IonHeader, IonRadio, IonRadioGroup, IonTitle, IonToolbar, MathTextComponent],
  template: `
    <ion-header><ion-toolbar><ion-title>Practicar</ion-title></ion-toolbar></ion-header>
    <ion-content>
      <main class="page-shell">
        @if (question(); as current) {
          <h1>Pregunta {{ index() + 1 }} de {{ session.questions.length }}</h1>
          <ion-card class="panel">
            <p class="quiz-stem"><app-math-text [text]="current.stem" /></p>
            <ion-radio-group [value]="selected()" (ionChange)="choose($event.detail.value)" aria-label="Elige una alternativa">
              @for (letter of letters; track letter) {
                <ion-radio [value]="letter" labelPlacement="end" justify="start" alignment="center" [class.chosen]="letter === selected()">
                  <span class="quiz-option"><span class="letter-badge">{{ letter }}</span> <app-math-text [text]="current.options[letter]" /></span>
                </ion-radio>
              }
            </ion-radio-group>
            <div class="actions">
              @if (index() > 0) { <ion-button fill="outline" (click)="previous()">Anterior</ion-button> }
              <ion-button [disabled]="!selected()" (click)="next()">{{ index() === session.questions.length - 1 ? 'Ver resultados' : 'Siguiente' }}</ion-button>
            </div>
          </ion-card>
        }
      </main>
    </ion-content>
  `,
  styles: `
    .quiz-stem { overflow-x: auto; font-size: 1.125rem; }
    ion-radio-group { display: grid; gap: .625rem; min-inline-size: 0; }
    ion-radio {
      --color: var(--ion-color-medium);
      --color-checked: var(--ink-blue);
      display: block;
      min-inline-size: 0;
      padding: .625rem .75rem;
      border: 1px solid var(--border-control);
      border-radius: .65rem;
    }
    ion-radio.chosen { border-color: var(--ink-blue); background: var(--surface-blue); }
    .quiz-option { display: flex; align-items: baseline; gap: .65rem; }
    .quiz-option app-math-text { min-inline-size: 0; overflow: auto hidden; }
  `,
})
export class QuizPage {
  protected readonly session = inject(PracticeSessionService);
  private readonly progress = inject(ProgressService);
  private readonly router = inject(Router);
  protected readonly letters: OptionLetter[] = ['A', 'B', 'C', 'D'];
  protected readonly index = signal(0);
  protected readonly question = computed(() => this.session.questions[this.index()]);
  protected selected(): OptionLetter | undefined {
    const current = this.question();
    return current ? this.session.chosen(current.id) : undefined;
  }

  constructor() {
    if (!this.session.hasQuestions()) void this.router.navigateByUrl('/practicar', { replaceUrl: true });
  }

  protected choose(value: unknown): void {
    const current = this.question();
    if (current && this.letters.includes(value as OptionLetter)) this.session.answer(current.id, value as OptionLetter);
  }

  protected previous(): void {
    this.index.update((index) => Math.max(0, index - 1));
  }

  protected next(): void {
    if (!this.selected()) return;
    if (this.index() < this.session.questions.length - 1) {
      this.index.update((index) => index + 1);
      return;
    }
    this.progress.save({
      date: new Date().toISOString(),
      topic: this.session.topic,
      answers: snapshotAnswers(this.session.questions, this.session.answers),
    });
    void this.router.navigateByUrl('/practicar/resultado');
  }
}
