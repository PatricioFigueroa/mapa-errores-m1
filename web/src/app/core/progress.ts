import { Question } from './contracts';
import { Answer } from './error-map';

interface Outcome {
  correct: boolean;
  offeredErrors: string[];
  selectedErrors: string[];
}

export interface SavedAnswer extends Answer {
  outcome?: Outcome;
}

export interface Attempt {
  date: string;
  topic: string | null;
  answers: SavedAnswer[];
}

export function snapshotAnswers(questions: Question[], answers: Answer[]): SavedAnswer[] {
  const byId = new Map(questions.map((question) => [question.id, question]));
  return answers.map((answer) => {
    const question = byId.get(answer.questionId);
    if (!question) return answer;
    const correct = answer.chosen === question.answer;
    const templateErrors = (tags: Question['tags'][keyof Question['tags']]) =>
      (tags ?? []).filter(({ source }) => source === 'gold').map(({ error }) => error);
    const offeredErrors = Object.entries(question.tags)
      .filter(([letter]) => letter !== question.answer)
      .flatMap(([, tags]) => templateErrors(tags));
    const selectedErrors = correct ? [] : templateErrors(question.tags[answer.chosen]);
    return {
      ...answer,
      outcome: { correct, offeredErrors: [...new Set(offeredErrors)], selectedErrors: [...new Set(selectedErrors)] },
    };
  });
}

export interface CategoryProgress {
  error: string;
  offered: number;
  selected: number;
}

export function summarizeProgress(attempts: Attempt[]) {
  const categories = new Map<string, CategoryProgress>();
  let total = 0;
  let correct = 0;
  let unclassified = 0;
  let legacy = 0;

  for (const { answers } of attempts) {
    for (const { outcome } of answers) {
      if (!outcome) {
        legacy++;
        continue;
      }
      total++;
      if (outcome.correct) correct++;
      else if (!outcome.selectedErrors.length) unclassified++;

      const selectedErrors = new Set(outcome.selectedErrors);
      for (const error of new Set(outcome.offeredErrors)) {
        const entry = categories.get(error) ?? { error, offered: 0, selected: 0 };
        entry.offered++;
        if (selectedErrors.has(error)) entry.selected++;
        categories.set(error, entry);
      }
    }
  }
  return { total, correct, unclassified, legacy, categories: [...categories.values()] };
}

export function isSavedAnswer(value: unknown): value is SavedAnswer {
  if (typeof value !== 'object' || value === null) return false;
  const { questionId, chosen, outcome } = value as Partial<SavedAnswer>;
  if (typeof questionId !== 'string' || !chosen || !['A', 'B', 'C', 'D'].includes(chosen)) return false;
  if (outcome === undefined) return true;
  return outcome !== null && typeof outcome.correct === 'boolean' &&
    Array.isArray(outcome.offeredErrors) && outcome.offeredErrors.every((id) => typeof id === 'string') &&
    Array.isArray(outcome.selectedErrors) && outcome.selectedErrors.every((id) => outcome.offeredErrors.includes(id)) &&
    (!outcome.correct || outcome.selectedErrors.length === 0);
}
