/**
 * Human-readable date formatting for deadlines and task due dates.
 *
 * The backend stores normalised ISO-8601 instants (never prose). Rendering those
 * raw strings verbatim (`2026-12-05T13:41:01+00:00`) overwhelms tight cards and
 * tables; this helper formats them cleanly while preserving non-ISO strings if
 * any ever arrive from tests or legacy rows.
 */
export function formatDueDate(raw?: string | null): string {
  if (!raw) return '';
  const trimmed = raw.trim();
  if (!trimmed) return '';

  // Only treat ISO-like timestamps as parseable dates so short human labels in
  // unit fixtures (e.g. "Friday 5 PM") pass through unchanged.
  if (!/^\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}|$)/.test(trimmed)) {
    return trimmed;
  }

  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return trimmed;

  const sameYear = parsed.getFullYear() === new Date().getFullYear();
  const hasClockTime = /T\d{2}:\d{2}/.test(trimmed) && !/T00:00(?::00)?(?:Z|[+-]00:00)?$/.test(trimmed);

  const datePart = parsed.toLocaleDateString(undefined, {
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    ...(sameYear ? {} : { year: 'numeric' }),
  });

  if (!hasClockTime) return datePart;

  const timePart = parsed.toLocaleTimeString(undefined, {
    hour: 'numeric',
    minute: '2-digit',
  });
  return `${datePart}, ${timePart}`;
}
