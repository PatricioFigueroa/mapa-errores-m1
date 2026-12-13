import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideIonicAngular } from '@ionic/angular';
import { QuestionBankService } from '../core/question-bank.service';
import { ArtifactsService } from '../core/artifacts.service';
import { Bank, Catalog } from '../core/contracts';
import { HomePage } from './home.page';

const FIXTURES = resolve(process.cwd(), '../contracts/fixtures');
const bank = JSON.parse(readFileSync(resolve(FIXTURES, 'bank.json'), 'utf8')) as Bank;
const first = { ...bank, questions: [bank.questions[0]] };
const catalog = JSON.parse(readFileSync(resolve(FIXTURES, 'catalog.json'), 'utf8')) as Catalog;

describe('HomePage', () => {
  async function render() {
    TestBed.configureTestingModule({
      imports: [HomePage],
      providers: [
        provideRouter([]),
        provideIonicAngular({}),
        { provide: QuestionBankService, useValue: { bank: () => first, refresh: () => first } },
        { provide: ArtifactsService, useValue: { loadBank: () => Promise.resolve(bank), loadCatalog: () => Promise.resolve(catalog) } },
      ],
    });
    const fixture = TestBed.createComponent(HomePage);
    await fixture.whenStable();
    fixture.detectChanges();
    return fixture;
  }

  async function click(fixture: Awaited<ReturnType<typeof render>>, index: number) {
    const buttons = (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('button.option');
    buttons[index].click();
    await fixture.whenStable();
    fixture.detectChanges();
    return (fixture.nativeElement as HTMLElement).querySelector('.feedback')?.textContent ?? '';
  }

  it('names the likely error when a distractor is chosen', async () => {
    const fixture = await render();
    const text = await click(fixture, 0);
    expect(text).toContain('Incorrecto');
    expect(text).toContain('Suma numeradores y denominadores por separado al sumar fracciones');
  });

  it('confirms the correct answer', async () => {
    const fixture = await render();
    expect(await click(fixture, 1)).toContain('Correcto');
  });
});
