import { OptionLetter } from '../core/contracts';

export const LETTERS: OptionLetter[] = ['A', 'B', 'C', 'D'];
export const CATEGORIES = ['catalog', 'ambiguous', 'out_of_catalog'] as const;
export type TeacherCategory = (typeof CATEGORIES)[number];

export interface TeacherQuestion {
  stem: string;
  options: Record<OptionLetter, string>;
  answer: OptionLetter;
}

export interface TeacherLabel {
  category: TeacherCategory;
  errors: string[];
}

export interface Judgment {
  category: '' | TeacherCategory;
  primary: string;
  secondary: string;
}

export interface ReviewedQuestion extends TeacherQuestion {
  id: string;
  labels: Partial<Record<OptionLetter, TeacherLabel>>;
}

export interface TeacherExport {
  version: 1;
  source: 'teacher';
  questions: ReviewedQuestion[];
}

export function buildTeacherLabels(
  correct: OptionLetter,
  judgments: Partial<Record<OptionLetter, Judgment>>,
  knownIds: ReadonlySet<string>,
): ReviewedQuestion['labels'] | null {
  const labels: ReviewedQuestion['labels'] = {};
  for (const letter of LETTERS) {
    if (letter === correct) continue;
    const judgment = judgments[letter];
    if (!judgment?.category || !CATEGORIES.includes(judgment.category)) return null;
    const { category, primary, secondary } = judgment;
    const errors = category === 'catalog' ? (secondary ? [primary, secondary] : [primary]) : [];
    if (errors.some((id) => !knownIds.has(id)) || new Set(errors).size !== errors.length) return null;
    labels[letter] = { category, errors };
  }
  return labels;
}

export async function teacherQuestionId({ stem, options, answer }: TeacherQuestion): Promise<string> {
  const content = JSON.stringify([stem.trim(), ...LETTERS.map((letter) => options[letter].trim()), answer]);
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(content));
  const hex = [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, '0')).join('');
  return `teacher-${hex}`;
}

export function serializeTeacherReviews(questions: ReviewedQuestion[]): string {
  const data: TeacherExport = {
    version: 1,
    source: 'teacher',
    questions: questions.map(({ id, stem, options, answer, labels }) => ({
      id, stem, options: { A: options.A, B: options.B, C: options.C, D: options.D }, answer,
      labels: Object.fromEntries(LETTERS.filter((letter) => letter !== answer).map((letter) => {
        const { category, errors } = labels[letter]!;
        return [letter, { category, errors }];
      })),
    })),
  };
  return JSON.stringify(data, null, 2) + '\n';
}
