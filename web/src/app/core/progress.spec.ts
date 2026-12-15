import { Question } from './contracts';
import { snapshotAnswers, summarizeProgress } from './progress';
import { ProgressService } from './progress.service';

const first: Question = {
  id: 'same-template-1', topic: 'fracciones', stem: 'Pregunta de ejemplo',
  options: { A: 'a', B: 'b', C: 'c', D: 'd' }, answer: 'A',
  tags: {
    B: [{ error: 'E001', source: 'gold', score: 1 }],
    C: [{ error: 'E001', source: 'gold', score: 1 }, { error: 'E002', source: 'gold', score: 1 }],
    D: [{ error: 'E003', source: 'model', score: 0.9 }],
  },
};

describe('progress snapshots', () => {
  it('counts exposures once per answered question and keeps conclusions after a shuffle and reload', () => {
    const storage = new ProgressService();
    storage.clear();
    const date = '2026-12-15';
    const topic = 'fracciones';
    const second: Question = {
      ...first, answer: 'B', options: { A: 'b', B: 'a', C: 'c', D: 'd' },
      tags: { A: first.tags.B, C: first.tags.C, D: first.tags.D },
    };
    storage.save({ date, topic, answers: [{ questionId: first.id, chosen: 'A' }] });
    storage.save({ date, topic, answers: snapshotAnswers([first], [{ questionId: first.id, chosen: 'A' }]) });
    storage.save({ date, topic, answers: snapshotAnswers([second], [{ questionId: second.id, chosen: 'A' }]) });
    storage.save({ date, topic, answers: snapshotAnswers([second], [{ questionId: second.id, chosen: 'D' }]) });

    expect(summarizeProgress(new ProgressService().list())).toEqual({
      total: 3, correct: 1, unclassified: 1, legacy: 1,
      categories: [{ error: 'E001', selected: 1, offered: 3 }, { error: 'E002', selected: 0, offered: 3 }],
    });
    storage.clear();
  });
});
