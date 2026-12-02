import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';

interface ShortcutsDialogProps {
  open: boolean;
  onClose: () => void;
}

interface ShortcutEntry {
  keys: string[];
  description: string;
}

const SHORTCUT_GROUPS: { title: string; items: ShortcutEntry[] }[] = [
  {
    title: 'Navigation',
    items: [
      { keys: ['Ctrl', '1'], description: 'Go to Overview' },
      { keys: ['Ctrl', '2'], description: 'Go to Mail' },
      { keys: ['Ctrl', '3'], description: 'Go to Tasks' },
      { keys: ['Ctrl', '4'], description: 'Go to Deadlines' },
      { keys: ['Ctrl', '5'], description: 'Go to Accounts' },
      { keys: ['Ctrl', '6'], description: 'Go to Settings' },
    ],
  },
  {
    title: 'Search & Mail',
    items: [
      { keys: ['Ctrl', 'K'], description: 'Focus global search' },
      { keys: ['↑', '↓'], description: 'Move between messages or sidebar items' },
      { keys: ['Home', 'End'], description: 'Jump to first or last item' },
      { keys: ['Enter'], description: 'Open focused message in reader' },
      { keys: ['Esc'], description: 'Close dialog or leave search' },
      { keys: ['?'], description: 'Show keyboard shortcuts' },
    ],
  },
];

/**
 * Discoverable, accessible keyboard shortcuts dialog.
 * Only lists shortcuts that are genuinely wired in Alfred.
 */
export function ShortcutsDialog({ open, onClose }: ShortcutsDialogProps) {
  const dialogRef = useRef<HTMLDivElement>(null);
  const closeRef = useRef<HTMLButtonElement>(null);
  const openerRef = useRef<Element | null>(null);

  useEffect(() => {
    if (!open) return;
    openerRef.current = document.activeElement;
    const frame = requestAnimationFrame(() => {
      closeRef.current?.focus();
    });
    return () => {
      cancelAnimationFrame(frame);
      const opener = openerRef.current as HTMLElement | null;
      if (opener && opener.isConnected) opener.focus();
    };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key !== 'Tab') return;
      const root = dialogRef.current;
      if (!root) return;
      const focusables = Array.from(
        root.querySelectorAll<HTMLElement>(
          'button:not([disabled]), [href], input:not([disabled]), ' +
          'select:not([disabled]), textarea:not([disabled]), ' +
          '[tabindex]:not([tabindex="-1"])'
        )
      );
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="source-preview-backdrop" onClick={onClose}>
      <div
        ref={dialogRef}
        className="source-preview shortcuts-dialog"
        role="dialog"
        aria-modal="true"
        aria-labelledby="shortcuts-dialog-title"
        onClick={e => e.stopPropagation()}
      >
        <div className="source-preview-head">
          <h2 id="shortcuts-dialog-title" className="shortcuts-dialog-title">
            Keyboard shortcuts
          </h2>
          <span className="spacer" />
          <button
            ref={closeRef}
            type="button"
            className="icon-btn"
            aria-label="Close keyboard shortcuts"
            onClick={onClose}
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>

        <div className="shortcuts-dialog-body">
          {SHORTCUT_GROUPS.map(group => (
            <section key={group.title} className="shortcuts-group">
              <h3 className="shortcuts-group-title">{group.title}</h3>
              <dl className="shortcuts-list">
                {group.items.map(item => (
                  <div key={item.description} className="shortcuts-row">
                    <dt className="shortcuts-desc">{item.description}</dt>
                    <dd className="shortcuts-keys">
                      {item.keys.map((key, idx) => (
                        <span key={key} className="shortcuts-key-wrap">
                          {idx > 0 && <span className="shortcuts-key-sep">+</span>}
                          <kbd className="shortcuts-kbd">{key}</kbd>
                        </span>
                      ))}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          ))}
        </div>
      </div>
    </div>
  );
}
