import { Bank, OptionLetter, Question } from './contracts';

/** Seeded random helpers for templates. */
export class Rand {
  private state: number;

  constructor(seed: number) {
    this.state = seed >>> 0;
  }

  /** Uniform float in [0, 1) (mulberry32). */
  next(): number {
    this.state = (this.state + 0x6d2b79f5) >>> 0;
    let value = this.state;
    value = Math.imul(value ^ (value >>> 15), value | 1);
    value ^= value + Math.imul(value ^ (value >>> 7), value | 61);
    return ((value ^ (value >>> 14)) >>> 0) / 4294967296;
  }

  /** Integer in [min, max], both included. */
  int(min: number, max: number): number {
    return min + Math.floor(this.next() * (max - min + 1));
  }

  pick<T>(values: readonly T[]): T {
    return values[Math.floor(this.next() * values.length)];
  }
}

/** One wrong option: the text a student gets by making `error` (a catalogue id), or null when no entry fits. */
export interface Wrong { text: string; error: string | null }

export interface Draft {
  stem: string;
  correct: string;
  solution: string;
  wrong: Wrong[];
}

/** A question template. `build` must compute every option from the random values it draws. */
export interface Template {
  id: string;
  topic: string;
  build(rand: Rand): Draft;
}

const LETTERS: OptionLetter[] = ['A', 'B', 'C', 'D'];

/** Builds one question, redrawing until the four options are distinct. */
export function generateQuestion(template: Template, seed: number, id = `${template.id}-${seed}`): Question {
  const rand = new Rand(seed);
  for (let attempt = 0; attempt < 50; attempt++) {
    const draft = template.build(rand);
    const texts = [draft.correct, ...draft.wrong.map((wrong) => wrong.text)];
    if (draft.wrong.length !== 3 || new Set(texts).size !== 4) continue;
    const order = [0, 1, 2, 3];
    for (let index = order.length - 1; index > 0; index--) {
      const other = Math.floor(rand.next() * (index + 1));
      [order[index], order[other]] = [order[other], order[index]];
    }
    const options = {} as Record<OptionLetter, string>;
    const tags: Question['tags'] = {};
    let answer: OptionLetter = 'A';
    order.forEach((source, position) => {
      const letter = LETTERS[position];
      options[letter] = texts[source];
      if (source === 0) {
        answer = letter;
      } else {
        const error = draft.wrong[source - 1].error;
        tags[letter] = error ? [{ error, score: 1, source: 'gold' }] : [];
      }
    });
    return { id, topic: template.topic, skill: 'Resolver problemas', stem: draft.stem, options, answer, solution: draft.solution, tags };
  }
  throw new Error(`Template ${template.id} could not produce four distinct options`);
}

/** A practice bank with `perTemplate` freshly drawn questions per template. */
export function generateBank(templates: readonly Template[], seed: number, perTemplate = 2): Bank {
  const rand = new Rand(seed);
  const questions = templates.flatMap((template) =>
    Array.from({ length: perTemplate }, (_, index) => generateQuestion(template, rand.int(1, 2 ** 31), `${template.id}-${index + 1}`)),
  );
  return { version: 1, questions };
}

/** LaTeX for the reduced fraction p/q, as an integer when q divides p. */
export function frac(p: number, q: number): string {
  if (q === 0) throw new Error('zero denominator');
  const divisor = gcd(Math.abs(p), Math.abs(q)) || 1;
  let [n, d] = [p / divisor, q / divisor];
  if (d < 0) [n, d] = [-n, -d];
  if (d === 1) return `${n}`;
  return `${n < 0 ? '-' : ''}\\frac{${Math.abs(n)}}{${d}}`;
}

function gcd(a: number, b: number): number {
  return b === 0 ? a : gcd(b, a % b);
}

/** Wraps LaTeX in inline math delimiters. */
export const m = (latex: string | number): string => `$${latex}$`;
