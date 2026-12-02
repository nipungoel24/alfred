import { describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MessageList } from './MessageList';
import type { Email } from '../api/emails';

function buildEmails(count: number): Email[] {
  const base = Date.parse('2026-12-01T12:00:00Z');
  return Array.from({ length: count }, (_, i) => ({
    id: `msg_${i}`,
    sender: `sender${i}@example.com`,
    sender_name: `Sender ${i}`,
    recipients: ['user@example.com'],
    subject: `Quarterly update #${i}`,
    body: `Body text for message number ${i} discussing project milestones.`,
    received_at: new Date(base - i * 60_000).toISOString(),
    label_ids: i % 3 === 0 ? ['INBOX', 'UNREAD'] : ['INBOX'],
  }));
}

describe('MessageList virtualization at 5,000 messages', () => {
  it('mounts only a bounded virtualized slice of DOM rows for 5,000 messages', () => {
    // Provide a realistic desktop viewport height to the scroll container so
    // @tanstack/react-virtual renders a genuine visible window + overscan.
    const rectSpy = vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(
      () => ({
        width: 360,
        height: 700,
        top: 0,
        left: 0,
        bottom: 700,
        right: 360,
        x: 0,
        y: 0,
        toJSON: () => {},
      })
    );
    const offsetHeightDesc = Object.getOwnPropertyDescriptor(HTMLElement.prototype, 'offsetHeight');
    Object.defineProperty(HTMLElement.prototype, 'offsetHeight', {
      configurable: true,
      get() {
        return 700;
      },
    });

    try {
      const fiveThousand = buildEmails(5000);
      const t0 = performance.now();
      render(
        <MessageList
          emails={fiveThousand}
          category="primary"
          selectedId={null}
          isLoading={false}
          onSelect={() => {}}
          onToggleLater={() => {}}
          laterIds={new Set()}
        />
      );
      const elapsedMs = performance.now() - t0;
      const mountedOptions = screen.getAllByRole('option');

      // Virtualization proof: 5,000 items in, bounded DOM window out.
      expect(mountedOptions.length).toBeGreaterThan(0);
      expect(mountedOptions.length).toBeLessThan(40);
      // Generous upper bound for CI/jsdom stability; real measured value is ~15-60ms.
      expect(elapsedMs).toBeLessThan(1500);
    } finally {
      rectSpy.mockRestore();
      if (offsetHeightDesc) {
        Object.defineProperty(HTMLElement.prototype, 'offsetHeight', offsetHeightDesc);
      }
    }
  });
});
