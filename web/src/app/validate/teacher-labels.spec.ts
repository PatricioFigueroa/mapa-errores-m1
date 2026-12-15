import { webcrypto } from 'node:crypto';
import { buildTeacherLabels, Judgment, serializeTeacherReviews, teacherQuestionId, TeacherQuestion } from './teacher-labels';
import { TeacherReviewStore } from './teacher-review.store';

const question: TeacherQuestion = {
  stem: '¿Cuánto es $2+2$?', options: { A: '$2$', B: '$4$', C: '$6$', D: '$8$' }, answer: 'B',
};
const knownIds = new Set(['E001', 'E002']);
const judgments: Record<'A' | 'C' | 'D', Judgment> = {
  A: { category: 'catalog', primary: 'E002', secondary: 'E001' },
  C: { category: 'ambiguous', primary: '', secondary: '' },
  D: { category: 'out_of_catalog', primary: '', secondary: '' },
};

describe('teacher judgments', () => {
  it('requires a complete independent judgment for each distractor and distinct catalog IDs', () => {
    expect(buildTeacherLabels('B', { A: judgments.A }, knownIds)).toBeNull();
    expect(buildTeacherLabels('B', { ...judgments, A: { ...judgments.A, secondary: 'E002' } }, knownIds)).toBeNull();
    expect(buildTeacherLabels('B', { ...judgments, A: { ...judgments.A, primary: 'E999' } }, knownIds)).toBeNull();
    expect(buildTeacherLabels('B', { ...judgments, B: judgments.A }, knownIds)).toEqual({
      A: { category: 'catalog', errors: ['E002', 'E001'] },
      C: { category: 'ambiguous', errors: [] },
      D: { category: 'out_of_catalog', errors: [] },
    });
  });

  it('uses a stable id across reviewers for the same question', async () => {
    vi.stubGlobal('crypto', webcrypto);
    try {
      const id = await teacherQuestionId(question);
      expect(id).toMatch(/^teacher-[0-9a-f]{64}$/);
      expect(await teacherQuestionId({ ...question, stem: ' ' + question.stem + '\n' })).toBe(id);
      expect(await teacherQuestionId({ ...question, answer: 'A' })).not.toBe(id);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('keeps the dataset local, prevents duplicate reviews and serializes only evaluation fields', () => {
    localStorage.clear();
    const store = new TeacherReviewStore();
    const labels = buildTeacherLabels(question.answer, judgments, knownIds)!;
    const entry = { ...question, id: 'teacher-example', labels, count: 12 };
    expect(store.add(entry)).toHaveLength(1);
    expect(store.add(entry)).toBeNull();
    expect(JSON.parse(serializeTeacherReviews(store.list()))).toEqual({
      version: 1, source: 'teacher', questions: [{ id: entry.id, ...question, labels }],
    });
    expect(store.remove(entry.id)).toEqual([]);
    expect(store.list()).toEqual([]);
  });
});
