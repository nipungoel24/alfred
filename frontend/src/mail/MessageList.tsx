import { useCallback, useEffect, useRef, useState } from 'react';
import { useVirtualizer } from '@tanstack/react-virtual';
import { MailOpen } from 'lucide-react';
import type { Email, MailCategory } from '../api/emails';
import { MessageRow } from './MessageRow';

interface MessageListProps {
  emails: Email[];
  category: MailCategory;
  selectedId: string | null;
  isLoading: boolean;
  /** Pointer activation, or any activation that should leave focus alone. */
  onSelect: (id: string) => void;
  /**
   * Keyboard activation (Enter/Space on a focused row). Split from `onSelect`
   * because a keyboard user has asked to *read* this message, so focus belongs
   * in the reader; a mouse user has not, and moving focus out from under the
   * cursor would be a surprise.
   */
  onActivate?: (id: string) => void;
  onToggleLater: (id: string) => void;
  laterIds: ReadonlySet<string>;
}

export function MessageList({
  emails, category, selectedId, isLoading, onSelect, onActivate, onToggleLater, laterIds,
}: MessageListProps) {
  const parentRef = useRef<HTMLDivElement | null>(null);
  const [scrollEl, setScrollEl] = useState<HTMLDivElement | null>(null);
  const setListRef = useCallback((node: HTMLDivElement | null) => {
    parentRef.current = node;
    setScrollEl(node);
  }, []);
  const [focusedId, setFocusedId] = useState<string | null>(selectedId);

  const virtualizer = useVirtualizer({
    count: emails.length,
    getScrollElement: () => scrollEl,
    estimateSize: () => 96,
    overscan: 8,
  });

  useEffect(() => {
    if (scrollEl) virtualizer.measure();
  }, [scrollEl, emails.length, virtualizer]);

  // Resolve the single roving tab stop: focused row if still present, else
  // selected row, else first row. Ensures Tab enters the list in one stop.
  const activeIndex = (() => {
    if (emails.length === 0) return -1;
    if (focusedId) {
      const idx = emails.findIndex(e => e.id === focusedId);
      if (idx !== -1) return idx;
    }
    if (selectedId) {
      const idx = emails.findIndex(e => e.id === selectedId);
      if (idx !== -1) return idx;
    }
    return 0;
  })();

  const activeId = activeIndex >= 0 ? emails[activeIndex].id : null;

  useEffect(() => {
    if (selectedId) setFocusedId(selectedId);
  }, [selectedId]);

  const handleFocusRow = useCallback((id: string) => {
    if (id === activeId) return;
    setFocusedId(prev => (prev === id ? prev : id));
  }, [activeId]);

  const moveFocusToIndex = useCallback(
    (nextIndex: number) => {
      if (emails.length === 0) return;
      const clamped = Math.max(0, Math.min(emails.length - 1, nextIndex));
      const target = emails[clamped];
      setFocusedId(target.id);
      virtualizer.scrollToIndex(clamped, { align: 'auto' });

      const findOption = () =>
        Array.from(
          parentRef.current?.querySelectorAll<HTMLElement>('[role="option"]') ?? []
        ).find(el => el.dataset.rowId === target.id);

      const node = findOption();
      if (node) {
        node.focus();
      } else {
        // If the virtualizer had to mount the row on scroll, focus on next frame.
        requestAnimationFrame(() => findOption()?.focus());
      }
    },
    [emails, virtualizer]
  );

  const handleListKeyDown = useCallback(
    (e: React.KeyboardEvent<HTMLDivElement>) => {
      if (emails.length === 0) return;
      // Do not hijack arrow keys if focus is inside an inner action button.
      if ((e.target as HTMLElement)?.tagName === 'BUTTON') return;

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        moveFocusToIndex(activeIndex + 1);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        moveFocusToIndex(activeIndex - 1);
      } else if (e.key === 'Home') {
        e.preventDefault();
        moveFocusToIndex(0);
      } else if (e.key === 'End') {
        e.preventDefault();
        moveFocusToIndex(emails.length - 1);
      }
    },
    [emails.length, activeIndex, moveFocusToIndex]
  );

  if (isLoading) {
    return (
      <div className="message-list" aria-busy="true" aria-label="Loading messages">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="skeleton-row">
            <div className="skeleton" style={{ width: '55%', height: 12 }} />
            <div className="skeleton" style={{ width: '80%', height: 12 }} />
            <div className="skeleton" style={{ width: '90%', height: 10 }} />
          </div>
        ))}
      </div>
    );
  }

  if (emails.length === 0) {
    return (
      <div className="message-list">
        <div className="empty-state">
          <MailOpen aria-hidden="true" />
          <p>No messages here.</p>
        </div>
      </div>
    );
  }

  return (
    <div
      ref={setListRef}
      className="message-list"
      role="listbox"
      aria-label="Messages"
      onKeyDown={handleListKeyDown}
    >
      <div style={{ height: virtualizer.getTotalSize(), width: '100%', position: 'relative' }}>
        {virtualizer.getVirtualItems().map(virtualRow => {
          const email = emails[virtualRow.index];
          return (
            <div
              key={email.id}
              className="message-row-slot"
              data-index={virtualRow.index}
              ref={virtualizer.measureElement}
              style={{
                position: 'absolute',
                top: 0,
                left: 0,
                width: '100%',
                transform: `translateY(${virtualRow.start}px)`,
              }}
            >
              <MessageRow
                email={email}
                category={category}
                selected={selectedId === email.id}
                tabbable={activeId === email.id}
                onSelect={onSelect}
                onActivate={onActivate ?? onSelect}
                onFocusRow={handleFocusRow}
                onToggleLater={onToggleLater}
                laterIds={laterIds}
              />
            </div>
          );
        })}
      </div>
    </div>
  );
}
