import { Component, inject, signal } from '@angular/core';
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
        @if (question(); as q) {
          <ion-card class="panel">
            <h2>Pregunta de ejemplo</h2>
            <p><app-math-text [text]="q.stem" /></p>
            <ul class="example-options">
              @for (letter of letters; track letter) {
                <li><span class="letter-badge">{{ letter }}</span> <app-math-text [text]="q.options[letter]" /></li>
              }
            </ul>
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
  `,
})
export class HomePage {
  protected readonly letters: OptionLetter[] = ['A', 'B', 'C', 'D'];
  protected readonly question = signal<Question | undefined>(undefined);

  constructor() {
    inject(ArtifactsService)
      .loadBank()
      .then((bank) => this.question.set(bank.questions.find((q) => q.id === 'F-01')))
      .catch(() => this.question.set(undefined));
  }
}
