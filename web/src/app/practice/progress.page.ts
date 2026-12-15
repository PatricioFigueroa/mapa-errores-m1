import { Component, computed, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { IonButton } from '@ionic/angular/ion-button';
import { IonCard } from '@ionic/angular/ion-card';
import { IonContent } from '@ionic/angular/ion-content';
import { IonHeader } from '@ionic/angular/ion-header';
import { IonTitle } from '@ionic/angular/ion-title';
import { IonToolbar } from '@ionic/angular/ion-toolbar';
import { ArtifactsService } from '../core/artifacts.service';
import { Catalog } from '../core/contracts';
import { pickPractice } from '../core/error-map';
import { summarizeProgress } from '../core/progress';
import { ProgressService } from '../core/progress.service';
import { QuestionBankService } from '../core/question-bank.service';
import { MathTextComponent } from '../shared/math-text.component';
import { PracticeSessionService } from './practice-session.service';

@Component({
  selector: 'app-practice-progress',
  imports: [IonButton, IonCard, IonContent, IonHeader, IonTitle, IonToolbar, MathTextComponent, RouterLink],
  templateUrl: './progress.page.html',
  styleUrl: './progress.page.scss',
})
export class ProgressPage {
  private readonly artifacts = inject(ArtifactsService);
  private readonly progress = inject(ProgressService);
  private readonly questions = inject(QuestionBankService);
  private readonly session = inject(PracticeSessionService);
  private readonly router = inject(Router);
  private readonly catalog = signal<Catalog | null>(null);
  protected readonly catalogFailed = signal(false);
  protected readonly report = signal(summarizeProgress(this.progress.list()));
  protected readonly confirmClear = signal(false);
  protected readonly status = signal('');
  protected readonly hasHistory = computed(() => this.report().total + this.report().legacy > 0);
  protected readonly categories = computed(() => {
    const catalogItems = new Map(this.catalog()?.items.map((item) => [item.id, item]));
    return this.report().categories.map((row) => ({
      ...row,
      name: catalogItems.get(row.error)?.name ?? row.error,
      activity: catalogItems.get(row.error)?.activity,
      canPractice: pickPractice(this.questions.bank(), row.error, [], 1).length > 0,
    })).sort((a, b) => b.selected - a.selected || b.offered - a.offered || a.name.localeCompare(b.name, 'es'));
  });
  protected readonly selected = computed(() => this.categories().filter((row) => row.selected > 0));
  protected readonly other = computed(() => this.categories().filter((row) => row.selected === 0));

  ionViewWillEnter(): void {
    this.report.set(summarizeProgress(this.progress.list()));
    this.confirmClear.set(false);
    this.status.set('');
    if (this.report().categories.length && !this.catalog()) void this.loadCatalog();
  }

  protected async loadCatalog(): Promise<void> {
    this.catalogFailed.set(false);
    try {
      this.catalog.set(await this.artifacts.loadCatalog());
    } catch {
      this.catalogFailed.set(true);
    }
  }

  protected practice(error: string): void {
    const questions = pickPractice(this.questions.refresh(), error, []);
    if (!questions.length) return;
    this.session.start(null, questions);
    void this.router.navigateByUrl('/practicar/cuestionario');
  }

  protected clear(): void {
    this.progress.clear();
    this.report.set(summarizeProgress([]));
    this.confirmClear.set(false);
    this.status.set('Se borró el historial de práctica de este navegador.');
  }
}
