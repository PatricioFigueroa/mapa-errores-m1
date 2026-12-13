import { Injectable } from '@angular/core';
import { Bank } from './contracts';
import { generateBank } from './generator';
import { TEMPLATES } from './templates';

/** Practice questions drawn from the templates; `refresh` draws new numbers. */
@Injectable({ providedIn: 'root' })
export class QuestionBankService {
  private current: Bank = generateBank(TEMPLATES, Date.now());

  bank(): Bank {
    return this.current;
  }

  refresh(): Bank {
    this.current = generateBank(TEMPLATES, Date.now());
    return this.current;
  }
}
