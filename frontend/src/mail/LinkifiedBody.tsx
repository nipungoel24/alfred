import { useMemo } from 'react';
import type { ReactNode } from 'react';
import LinkifyIt from 'linkify-it';
import { isAllowedExternalUrl } from '../lib/urlSecurity';
import { openExternalUrl } from '../lib/openExternal';

const linkify = new LinkifyIt();

/**
 * International phone numbers written with a leading "+" (E.164 style,
 * optionally grouped with spaces, dots, dashes or parentheses). Bare digit
 * runs are deliberately not matched: order numbers and amounts would turn
 * into dialable links.
 */
const PHONE_RE = /\+\d[\d\s().-]{6,18}\d/g;
const EMAIL_RE = /\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g;

interface LinkSpan {
  start: number;
  end: number;
  text: string;
  url: string;
}

function isSafeUrl(url: string): boolean {
  return isAllowedExternalUrl(url);
}

/** Every link in `text`, sorted, non-overlapping. Exported for tests. */
export function findLinks(text: string): LinkSpan[] {
  const spans: LinkSpan[] = [];
  for (const m of linkify.match(text) ?? []) {
    // linkify-it reports `index` as the start and `lastIndex` as the
    // absolute end offset. Adding them together (as this file once did)
    // skips text after every link and swallows the next match.
    spans.push({ start: m.index, end: m.lastIndex, text: m.text, url: m.url });
  }
  // linkify-it bundles a limited legacy TLD list and skips modern domains such
  // as `.dev` or `.app`; fill those in explicitly while avoiding overlaps.
  for (const m of text.matchAll(EMAIL_RE)) {
    const start = m.index ?? 0;
    const raw = m[0];
    spans.push({ start, end: start + raw.length, text: raw, url: `mailto:${raw}` });
  }
  for (const m of text.matchAll(PHONE_RE)) {
    const start = m.index ?? 0;
    const raw = m[0];
    const digits = raw.replace(/[^\d+]/g, '');
    if (digits.length < 8 || digits.length > 16) continue;
    spans.push({ start, end: start + raw.length, text: raw, url: `tel:${digits}` });
  }
  spans.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
  const result: LinkSpan[] = [];
  for (const s of spans) {
    const prev = result[result.length - 1];
    if (prev && s.start < prev.end) continue;
    result.push(s);
  }
  return result;
}

interface LinkifiedBodyProps {
  text: string;
  className?: string;
}

export function LinkifiedBody({ text, className }: LinkifiedBodyProps) {
  const elements = useMemo(() => {
    if (!text) return null;
    const links = findLinks(text);
    if (links.length === 0) return text;

    const parts: (string | ReactNode)[] = [];
    let cursor = 0;
    for (const link of links) {
      if (link.start > cursor) parts.push(text.slice(cursor, link.start));
      if (!isSafeUrl(link.url)) {
        // Unsafe scheme: keep the text, drop the link.
        parts.push(link.text);
      } else {
        parts.push(
          <a
            key={`link-${link.start}`}
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            className="reader-link"
            onClick={(e) => {
              e.preventDefault();
              // A rejected scheme throws; the safe outcome is that the link
              // simply does not open.
              void openExternalUrl(link.url).catch(() => undefined);
            }}
          >
            {link.text}
          </a>
        );
      }
      cursor = link.end;
    }
    if (cursor < text.length) parts.push(text.slice(cursor));
    return parts;
  }, [text]);

  return <div className={className}>{elements}</div>;
}
