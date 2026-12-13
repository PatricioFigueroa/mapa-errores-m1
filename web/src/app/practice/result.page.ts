import { Component, inject, signal } from '@angular/core';
import { QuestionBankService } from '../core/question-bank.service';
import { Router, RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/ion-button';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ArtifactsService } from '../core/artifacts.service';
import { Bank, Catalog, OptionLetter, Question } from '../core/contracts';
import { Answer, ErrorEvidence, buildErrorMap, pickPractice, summarize } from '../core/error-map';
import { ProgressService } from '../core/progress.service';
import { MathTextComponent } from '../shared/math-text.component';
import { PracticeSessionService } from './practice-session.service';

@Component({
  selector: 'app-practice-result',
  imports: [IonButton, IonCard, IonContent, IonHeader, IonTitle, IonToolbar, MathTextComponent, RouterLink],
  template: `
    <ion-header><ion-toolbar><ion-title>Tu mapa de errores</ion-title></ion-toolbar></ion-header>
    <ion-content>
      <main class="page-shell">
        @if (bank(); as loadedBank) {
          @if (catalog(); as loadedCatalog) {
            <div class="page-intro">
              <h1>Resultado: {{ summary(loadedBank, session.answers).correct }} de {{ summary(loadedBank, session.answers).total }} correctas</h1>
              <p role="note">El mapa es una hipótesis, no un diagnóstico seguro.</p>
            </div>
            @if (summary(loadedBank, session.answers).undiagnosed > 0) {
              <p class="notice">{{ summary(loadedBank, session.answers).undiagnosed }} {{ summary(loadedBank, session.answers).undiagnosed === 1 ? 'respuesta quedó' : 'respuestas quedaron' }} sin diagnóstico claro.</p>
            }
            @for (item of errors(loadedBank, session.answers, 'pattern'); track item.error) {
              @if (catalogItem(loadedCatalog, item.error); as detail) {
                <ion-card class="panel pattern">
                  <h2>Patrón: <app-math-text [text]="detail.name" /></h2>
                  <p><app-math-text [text]="detail.description" /></p>
                  <p class="notice"><app-math-text [text]="detail.activity" /></p>
                  <p>Respaldado por: {{ questionLabels(item.questionIds) }}</p>
                  @if (practiceQuestions(loadedBank, item).length > 0) {
                    <div class="actions"><ion-button (click)="practice(loadedBank, item)">Practicar este error</ion-button></div>
                  }
                </ion-card>
              }
            }
            @for (item of errors(loadedBank, session.answers, 'possible'); track item.error) {
              @if (catalogItem(loadedCatalog, item.error); as detail) {
                <ion-card class="panel">
                  <h2>Posible error: <app-math-text [text]="detail.name" /></h2>
                  <p><app-math-text [text]="detail.description" /></p>
                  <p class="notice"><app-math-text [text]="detail.activity" /></p>
                  <p>Se observó en: {{ questionLabels(item.questionIds) }}</p>
                  @if (practiceQuestions(loadedBank, item).length > 0) {
                    <div class="actions"><ion-button fill="outline" (click)="practice(loadedBank, item)">Practicar este error</ion-button></div>
                  }
                </ion-card>
              }
            }
            <section class="page-section" aria-labelledby="review-heading">
              <h2 id="review-heading">Revisión de respuestas</h2>
              @for (review of reviews(loadedBank, session.questions, session.answers); track review.question.id) {
                <ion-card class="panel">
                  <h3>Pregunta {{ questionNumber(review.question.id) }} — <app-math-text [text]="review.question.stem" /></h3>
                  <p>Elegiste {{ review.chosen ?? 'sin respuesta' }}. Correcta: {{ review.question.answer }}.</p>
                  @if (review.question.solution) { <p><app-math-text [text]="review.question.solution" /></p> }
                </ion-card>
              }
            </section>
            <div class="actions">
              <ion-button fill="outline" (click)="clearProgress()">Borrar mi progreso</ion-button>
              <ion-button routerLink="/practicar">Volver a los temas</ion-button>
            </div>
          }
        } @else if (failed()) {
          <p class="notice notice-error" role="alert">No se pudo cargar el resultado.</p>
        } @else {
          <p role="status">Cargando resultado…</p>
        }
      </main>
    </ion-content>
  `,
  styles: '.panel.pattern { border-inline-start: 3px solid var(--ion-color-primary); }',
})
export class ResultPage {
  protected readonly session = inject(PracticeSessionService);
  private readonly artifacts = inject(ArtifactsService);
  private readonly questions = inject(QuestionBankService);
  private readonly progress = inject(ProgressService);
  private readonly router = inject(Router);
  protected readonly bank = signal<Bank | null>(null);
  protected readonly catalog = signal<Catalog | null>(null);
  protected readonly failed = signal(false);

  constructor() {
    if (!this.session.hasQuestions()) {
      void this.router.navigateByUrl('/practicar', { replaceUrl: true });
      return;
    }
    Promise.all([this.questions.bank(), this.artifacts.loadCatalog()])
      .then(([bank, catalog]) => { this.bank.set(bank); this.catalog.set(catalog); })
      .catch(() => this.failed.set(true));
  }

  protected summary(bank: Bank, answers: Answer[]) {
    return summarize(bank, answers);
  }

  protected errors(bank: Bank, answers: Answer[], kind: ErrorEvidence['kind']): ErrorEvidence[] {
    return buildErrorMap(bank, answers).filter((item) => item.kind === kind);
  }

  // Users see questions numbered by position; generated ids are internal template names.
  protected questionNumber(id: string): number {
    return this.session.questions.findIndex((question) => question.id === id) + 1;
  }

  protected questionLabels(ids: string[]): string {
    return ids.map((id) => `pregunta ${this.questionNumber(id)}`).join(', ');
  }

  protected catalogItem(catalog: Catalog, error: string) {
    return catalog.items.find((item) => item.id === error);
  }

  protected practiceQuestions(bank: Bank, item: ErrorEvidence): Question[] {
    return pickPractice(bank, item.error, this.session.answers.map((answer) => answer.questionId));
  }

  protected practice(bank: Bank, item: ErrorEvidence): void {
    this.session.start(this.session.topic, this.practiceQuestions(bank, item));
    void this.router.navigateByUrl('/practicar/cuestionario');
  }

  protected reviews(bank: Bank, questions: Question[], answers: Answer[]) {
    const choices = new Map(answers.map((answer) => [answer.questionId, answer.chosen]));
    return questions.map((question) => ({ question, chosen: choices.get(question.id) as OptionLetter | undefined }))
      .filter(({ question }) => bank.questions.some((candidate) => candidate.id === question.id));
  }

  protected clearProgress(): void {
    this.progress.clear();
  }
}
