import { readFileSync } from 'node:fs';
import { TestBed } from '@angular/core/testing';
import { By } from '@angular/platform-browser';
import { provideRouter } from '@angular/router';
import { IonButton, IonRadioGroup, provideIonicAngular } from '@ionic/angular';
import { Bank } from '../core/contracts';
import { PracticeSessionService } from './practice-session.service';
import { QuizPage } from './quiz.page';

const bank = JSON.parse(readFileSync('../contracts/fixtures/bank.json', 'utf8')) as Bank;

describe('QuizPage', () => {
  it('enables the next button after choosing an answer', () => {
    TestBed.configureTestingModule({ providers: [provideRouter([]), provideIonicAngular({})] });
    const session = TestBed.inject(PracticeSessionService);
    session.start(null, bank.questions);
    const fixture = TestBed.createComponent(QuizPage);
    fixture.detectChanges();
    const next = fixture.debugElement.query(By.directive(IonButton)).componentInstance as IonButton;
    expect(next.disabled).toBe(true);

    const group = fixture.debugElement.query(By.directive(IonRadioGroup)).nativeElement as HTMLElement & { value: string };
    group.value = 'A';
    group.dispatchEvent(new CustomEvent('ionChange', { detail: { value: 'A' }, bubbles: true }));
    fixture.detectChanges();

    expect(next.disabled).toBe(false);
  });
});
