import { describe, it, expect } from 'vitest';
import { formatDueDate } from './dates';

describe('formatDueDate', () => {
  it('formats ISO-8601 timestamps into human-readable dates without raw timezone suffixes', () => {
    const year = new Date().getFullYear();
    const iso = `${year}-12-05T13:41:01+00:00`;
    const formatted = formatDueDate(iso);
    expect(formatted).not.toContain('T13:41');
    expect(formatted).not.toContain('+00:00');
    expect(formatted).toContain('Dec');
    expect(formatted).toContain('5');
  });

  it('leaves empty inputs empty and non-ISO test fixture labels untouched', () => {
    expect(formatDueDate(null)).toBe('');
    expect(formatDueDate(undefined)).toBe('');
    expect(formatDueDate('Friday')).toBe('Friday');
  });
});
