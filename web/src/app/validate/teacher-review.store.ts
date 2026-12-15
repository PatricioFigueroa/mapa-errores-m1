import { Injectable } from '@angular/core';
import { CATEGORIES, LETTERS, ReviewedQuestion, serializeTeacherReviews } from './teacher-labels';

const STORAGE_KEY = 'mapa-errores:teacher-labels:v1';

@Injectable({ providedIn: 'root' })
export class TeacherReviewStore {
  list(): ReviewedQuestion[] {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === null) return [];
    const data = JSON.parse(saved);
    if (data?.version !== 1 || data?.source !== 'teacher' || !Array.isArray(data.questions) ||
        !data.questions.every(isReviewedQuestion)) {
      throw new Error('Invalid stored teacher reviews');
    }
    return data.questions;
  }

  add(question: ReviewedQuestion): ReviewedQuestion[] | null {
    const saved = this.list();
    if (saved.some(({ id }) => id === question.id)) return null;
    const updated = [...saved, question];
    localStorage.setItem(STORAGE_KEY, serializeTeacherReviews(updated));
    return updated;
  }

  remove(id: string): ReviewedQuestion[] {
    const updated = this.list().filter((question) => question.id !== id);
    if (updated.length) localStorage.setItem(STORAGE_KEY, serializeTeacherReviews(updated));
    else localStorage.removeItem(STORAGE_KEY);
    return updated;
  }
}

function isReviewedQuestion(value: unknown): value is ReviewedQuestion {
  if (typeof value !== 'object' || value === null) return false;
  const { id, stem, options, answer, labels } = value as Partial<ReviewedQuestion>;
  if (typeof id !== 'string' || typeof stem !== 'string' || !options || !answer || !LETTERS.includes(answer) || !labels) {
    return false;
  }
  return LETTERS.every((letter) => {
    if (typeof options[letter] !== 'string') return false;
    const label = labels[letter];
    if (letter === answer) return label === undefined;
    if (!label || !CATEGORIES.includes(label.category) || !Array.isArray(label.errors)) return false;
    if (label.category !== 'catalog') return label.errors.length === 0;
    return label.errors.length >= 1 && label.errors.length <= 2 &&
      label.errors.every((error) => typeof error === 'string') && new Set(label.errors).size === label.errors.length;
  });
}
