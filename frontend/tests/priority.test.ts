import { describe, expect, it } from 'vitest';
import { TASK_PRIORITIES } from '../src/api/emails';

describe('priority contract', () => {
  it('keeps the API priority values controlled and ordered', () => {
    expect(TASK_PRIORITIES).toEqual(['urgent', 'high', 'medium', 'low']);
  });
});
