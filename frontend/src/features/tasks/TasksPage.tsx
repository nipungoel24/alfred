import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useVirtualizer } from '@tanstack/react-virtual';
import { useCallback, useEffect, useState } from 'react';
import {
  tasks as fetchTasks, toggleTask, dismissTask, patchTaskPriority,
  TASK_PRIORITIES,
} from '../../api/emails';
import type { TaskPriority } from '../../api/emails';
import { Check, Trash2, Mail } from 'lucide-react';
import { SourceEmailPreview } from '../../mail/SourceEmailPreview';
import { EmptyState, ErrorState } from '../../components/ui/States';
import { useRetryPreservingFocus } from '../../lib/focus';
import { formatDueDate } from '../../lib/dates';

interface TasksPageProps {
  onOpenInMail?: (emailId: string) => void;
}

export function TasksPage({ onOpenInMail }: TasksPageProps) {
  const queryClient = useQueryClient();
  const [filter, setFilter] = useState<'pending' | 'completed' | 'all'>('pending');
  // Live-state architecture: store only the previewed task ID and derive
  // the task from the latest query data, so priority edits and toggles
  // reflect immediately without closing the preview.
  const [previewTaskId, setPreviewTaskId] = useState<string | null>(null);

  const {
    data: tasks = [],
    isLoading,
    isError,
    isFetching,
    refetch,
  } = useQuery({
    queryKey: ['tasks'],
    queryFn: fetchTasks,
  });

  // A successful retry unmounts the button that had focus, so the view heading
  // takes it. On a persistent failure the error stays put and focus does not move.
  const retry = useRetryPreservingFocus(refetch);

  const previewTask = previewTaskId ? (tasks.find(t => t.id === previewTaskId) ?? null) : null;

  // A dismissed task disappears from the active query — close cleanly.
  useEffect(() => {
    if (previewTaskId && !isLoading && !isFetching && !previewTask) {
      setPreviewTaskId(null);
    }
  }, [previewTaskId, previewTask, isLoading, isFetching]);

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ['tasks'] });

  const toggleMutation = useMutation({
    mutationFn: toggleTask,
    onSuccess: invalidate,
  });

  const dismissMutation = useMutation({
    mutationFn: dismissTask,
    onSuccess: invalidate,
  });

  const priorityMutation = useMutation({
    mutationFn: ({ id, priority }: { id: string; priority: TaskPriority }) =>
      patchTaskPriority(id, priority),
    onSuccess: invalidate,
  });

  const pendingTasks = tasks.filter(t => t.status === 'pending');
  const completedTasks = tasks.filter(t => t.status === 'completed');
  const displayTasks = filter === 'pending' ? pendingTasks : filter === 'completed' ? completedTasks : tasks;

  const [scrollEl, setScrollEl] = useState<HTMLDivElement | null>(null);
  const setListRef = useCallback((node: HTMLDivElement | null) => {
    setScrollEl(node);
  }, []);
  const rowVirtualizer = useVirtualizer({
    count: displayTasks.length,
    getScrollElement: () => scrollEl,
    estimateSize: () => 60,
    overscan: 8,
  });

  useEffect(() => {
    if (scrollEl) rowVirtualizer.measure();
  }, [scrollEl, displayTasks.length, rowVirtualizer]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'hidden' }}>
      <div className="page-head">
        <div>
          <h2 className="page-title">Tasks</h2>
          <div className="page-subtitle">
            {isError ? 'Runtime information unavailable' : `${pendingTasks.length} pending · ${completedTasks.length} completed`}
          </div>
        </div>
        {!isError && (
        <div style={{ display: 'flex', gap: 2, border: '1px solid var(--border-subtle)', borderRadius: 'var(--radius-sm)', background: 'var(--bg-input)' }}>
          {(['pending', 'completed', 'all'] as const).map(f => (
            <button
              key={f}
              type="button"
              className={`btn btn-sm ${filter === f ? 'btn-primary' : 'btn-ghost'}`}
              onClick={() => setFilter(f)}
              aria-pressed={filter === f}
            >
              {f.charAt(0).toUpperCase() + f.slice(1)}
            </button>
          ))}
        </div>
        )}
      </div>

      {/* "No pending tasks" is a claim about the user's work. Never show it
          because a request failed. */}
      {isError ? (
        <ErrorState
          title="Tasks couldn't load"
          body="Alfred could not read your tasks. This is a connection problem, not an empty list — any task you have is unaffected."
          onRetry={retry}
          retrying={isFetching}
        />
      ) : isLoading ? (
        <div style={{ padding: 'var(--space-4) var(--space-6)' }} aria-busy="true">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="skeleton-row">
              <div className="skeleton skeleton-line-md skeleton-w-55" />
              <div className="skeleton skeleton-line-sm skeleton-w-40" />
            </div>
          ))}
        </div>
      ) : displayTasks.length === 0 ? (
        <EmptyState
          title={
            filter === 'pending'
              ? 'No pending tasks'
              : filter === 'completed'
                ? 'No completed tasks'
                : 'No tasks yet'
          }
          body="Alfred derives tasks from your mail. Nothing has been detected for this filter."
        />
      ) : (
        <div ref={setListRef} style={{ flex: 1, overflowY: 'auto', minHeight: 0, padding: 'var(--space-2) var(--space-6)' }}>
          <div style={{ height: rowVirtualizer.getTotalSize(), width: '100%', position: 'relative' }}>
            {rowVirtualizer.getVirtualItems().map(virtualRow => {
              const task = displayTasks[virtualRow.index];
              const isCompleted = task.status === 'completed';
              return (
                <div
                  key={task.id}
                  data-index={virtualRow.index}
                  ref={rowVirtualizer.measureElement}
                  style={{
                    position: 'absolute',
                    top: 0,
                    left: 0,
                    width: '100%',
                    transform: `translateY(${virtualRow.start}px)`,
                  }}
                >
                  <div className="list-row task-row" style={{ borderBottom: virtualRow.index === displayTasks.length - 1 ? 'none' : undefined }}>
                    <button
                      type="button"
                      className={`task-checkbox ${isCompleted ? 'checked' : ''}`}
                      onClick={() => toggleMutation.mutate(task.id)}
                      disabled={toggleMutation.isPending}
                      aria-label={isCompleted ? 'Mark incomplete' : 'Mark complete'}
                    >
                      {isCompleted && <Check aria-hidden="true" />}
                    </button>
                    <div className="task-content">
                      <div className={`task-title ${isCompleted ? 'completed' : ''}`}>{task.title}</div>
                      {task.description && (
                        <div className="task-note">{task.description}</div>
                      )}
                      <div className="task-meta">
                        {task.due_at && (
                          <time className="task-due" dateTime={task.due_at} title={task.due_at}>
                            Due: {formatDueDate(task.due_at)}
                          </time>
                        )}
                        <label className="priority-edit" title="Task priority (your edit is kept)">
                          <select
                            value={task.priority ?? 'medium'}
                            onChange={e => priorityMutation.mutate({
                              id: task.id,
                              priority: e.target.value as TaskPriority,
                            })}
                            disabled={priorityMutation.isPending}
                            aria-label={`Priority for ${task.title}`}
                            className="priority-select"
                          >
                            {TASK_PRIORITIES.map(p => (
                              <option key={p} value={p}>{p}</option>
                            ))}
                          </select>
                        </label>
                      </div>
                    </div>
                    {/* The action group is a fixed-width column and always
                        renders both controls, so every row puts them at the
                        same x. It used to be two loose flex children, one of
                        them conditional, which moved the trash icon left or
                        right depending on whether the row had a source email. */}
                    <div className="task-actions">
                      <button
                        type="button"
                        className="task-action task-action-view"
                        onClick={() => setPreviewTaskId(task.id)}
                        disabled={!task.source_email_id}
                        aria-label={task.source_email_id
                          ? `View source email for ${task.title}`
                          : `No source email for ${task.title}`}
                        title={task.source_email_id ? 'View email' : 'No source email'}
                      >
                        <Mail size={14} aria-hidden="true" />
                        <span className="btn-label">View email</span>
                      </button>
                      <button
                        type="button"
                        className="task-action task-action-dismiss"
                        onClick={() => dismissMutation.mutate(task.id)}
                        disabled={dismissMutation.isPending}
                        aria-label={`Not a task: dismiss ${task.title}`}
                        title="Not a task"
                      >
                        <Trash2 aria-hidden="true" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {previewTask?.source_email_id && (
        <SourceEmailPreview
          emailId={previewTask.source_email_id}
          onClose={() => setPreviewTaskId(null)}
          onOpenInMail={onOpenInMail}
          relationship={
            <div className="source-relation">
              <div className="source-relation-label">Detected task</div>
              <div className="source-relation-title">{previewTask.title}</div>
              <div className="source-relation-row">
                <span className="field-label">Priority</span>
                <select
                  value={previewTask.priority ?? 'medium'}
                  onChange={e => priorityMutation.mutate({
                    id: previewTask.id,
                    priority: e.target.value as TaskPriority,
                  })}
                  disabled={priorityMutation.isPending}
                  aria-label={`Priority for ${previewTask.title}`}
                  className="priority-select"
                >
                  {TASK_PRIORITIES.map(p => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>
              <div className="source-relation-actions">
                <button
                  type="button"
                  className="source-relation-btn"
                  onClick={() => toggleMutation.mutate(previewTask.id)}
                  disabled={toggleMutation.isPending}
                >
                  <Check size={12} aria-hidden="true" />
                  {previewTask.status === 'completed' ? 'Mark incomplete' : 'Mark complete'}
                </button>
                <button
                  type="button"
                  className="source-relation-btn danger"
                  onClick={() => dismissMutation.mutate(previewTask.id)}
                  disabled={dismissMutation.isPending}
                  title="Durably reject this derived task"
                >
                  <Trash2 size={12} aria-hidden="true" />
                  Not a task
                </button>
              </div>
            </div>
          }
        />
      )}
    </div>
  );
}
