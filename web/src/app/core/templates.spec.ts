import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import katex from 'katex';
import { Catalog } from './contracts';
import { Rand, frac, generateBank, generateQuestion } from './generator';
import { TEMPLATES } from './templates';

const catalog = JSON.parse(readFileSync(resolve(process.cwd(), '../data/es/borradores/catalog.borrador.json'), 'utf8')) as Catalog;
const ids = new Set(catalog.items.map((item) => item.id));

function renders(text: string): boolean {
  const pieces = text.split('$');
  if (pieces.length % 2 === 0) return false;
  return pieces.every((piece, index) => {
    if (index % 2 === 0) return true;
    try {
      katex.renderToString(piece, { throwOnError: true });
      return true;
    } catch {
      return false;
    }
  });
}

describe('generator', () => {
  it('reduces fractions and keeps the sign in front', () => {
    expect(frac(6, 4)).toBe('\\frac{3}{2}');
    expect(frac(-6, 3)).toBe('-2');
    expect(frac(3, -9)).toBe('-\\frac{1}{3}');
  });

  it('draws the same question for the same seed', () => {
    expect(generateQuestion(TEMPLATES[0], 7)).toEqual(generateQuestion(TEMPLATES[0], 7));
    expect(new Rand(1).int(3, 3)).toBe(3);
  });

  it('gives a bank with unique ids', () => {
    const bank = generateBank(TEMPLATES, 42);
    expect(new Set(bank.questions.map((question) => question.id)).size).toBe(bank.questions.length);
  });

  for (const template of TEMPLATES) {
    it(`${template.id}: 300 draws give valid, renderable questions tagged with catalogue errors`, () => {
      const seen = new Set<string>();
      for (let seed = 1; seed <= 300; seed++) {
        const question = generateQuestion(template, seed);
        const options = Object.values(question.options);
        expect(new Set(options).size).toBe(4);
        for (const text of [question.stem, question.solution ?? '', ...options]) {
          if (!renders(text)) throw new Error(`${template.id} seed ${seed}: bad LaTeX in ${text}`);
        }
        for (const tags of Object.values(question.tags)) {
          for (const tag of tags ?? []) expect(ids.has(tag.error)).toBe(true);
        }
        seen.add(question.stem);
      }
      expect(seen.size).toBeGreaterThan(5);
    });
  }
});
