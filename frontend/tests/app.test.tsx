// @vitest-environment jsdom
import { describe, expect, it, vi, beforeEach, afterEach } from 'vitest';
import { render, screen, fireEvent, waitFor, cleanup, within } from '@testing-library/react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import App from '../src/App';
import { ThemeProvider } from '../src/theme/ThemeProvider';
import * as api from '../src/api/emails';

vi.mock('../src/api/emails', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../src/api/emails')>();
  return {
    ...actual,
    emails: vi.fn(),
    emailCounts: vi.fn(),
    emailDetails: vi.fn(),
    briefing: vi.fn(),
    analyze: vi.fn(),
    draft: vi.fn(),
    accounts: vi.fn(),
    connectGmail: vi.fn(),
    syncAccount: vi.fn(),
    deleteAccount: vi.fn(),
    tasks: vi.fn(),
    toggleTask: vi.fn(),
    deleteTask: vi.fn(),
    health: vi.fn(),
    regenerateBriefing: vi.fn(),
  };
});

describe('Alfred Frontend Application', () => {
  const mockEmails = [
    {
      id: 'email_a',
      sender: 'billing@saas.com',
      sender_name: 'Billing',
      subject: 'Payment failed - action required today',
      body: 'Our payment processor rejected the subscription renewal.',
      recipients: ['user@domain.com'],
      received_at: '2026-08-17T09:00:00Z',
      label_ids: ['INBOX', 'UNREAD', 'CATEGORY_PERSONAL'],
      analysis: {
        short_summary: 'SaaS payment rejected',
        category: 'finance',
        priority: 'urgent',
        priority_score: 95,
        reason_for_priority: 'Service interruption today',
        needs_reply: true,
        action_items: [{ description: 'Update card by 5 PM' }],
        deadlines: [{ description: 'Pay invoice', due_at: 'before 5 PM today', confidence: 'explicit' }],
        important_details: [],
      },
    },
    {
      id: 'email_b',
      sender: 'newsletter@tech.com',
      sender_name: 'Tech Digest',
      subject: 'Weekly Tech Digest',
      body: 'Welcome to your weekly tech digest.',
      recipients: ['user@domain.com'],
      received_at: '2026-08-16T09:00:00Z',
      label_ids: ['INBOX', 'CATEGORY_PROMOTIONS'],
      analysis: null,
    },
  ];

  const mockBriefing = {
    executive_summary: 'One payment failed. Tech newsletter received.',
    total_emails: 2,
    urgent_count: 1,
    high_priority_count: 0,
    needs_reply_count: 1,
    deadline_count: 1,
    top_attention_items: [
      {
        email_id: 'email_a',
        sender: 'Billing',
        subject: 'Payment failed - action required today',
        short_summary: 'SaaS payment rejected',
        priority: 'urgent',
        why_it_matters: 'Service interruption today',
        deadline: 'before 5 PM today',
        needs_reply: true,
      },
    ],
    important_updates: [],
    can_wait_or_review_later: [],
  };

  const mockAccounts = [
    {
      id: 'gmail_user',
      provider: 'gmail',
      email_address: 'user@gmail.com',
      display_name: 'User',
      connection_status: 'connected',
      last_sync_at: '2026-08-15T09:00:00Z',
    },
  ];

  const mockTasks = [
    {
      id: 'task_email_a_0',
      source_email_id: 'email_a',
      source_thread_id: 'thread_a',
      title: 'Update card by 5 PM',
      description: 'Owner: Billing',
      due_at: '5 PM today',
      priority: 'urgent',
      status: 'pending',
      created_at: '2026-08-15T09:00:00Z',
    },
  ];

  let queryClient: QueryClient;

  beforeEach(() => {
    global.EventSource = class {
      onmessage: (event: MessageEvent) => void = () => {};
      onerror: () => void = () => {};
      close = vi.fn();
      constructor() {}
    } as unknown as typeof EventSource;

    queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false, staleTime: Infinity } },
    });
    vi.clearAllMocks();
    vi.mocked(api.emails).mockResolvedValue(mockEmails as never);
    vi.mocked(api.emailCounts).mockResolvedValue({
      active_inbox: 2,
      excluded: 0,
      categories: { primary: 1, promotions: 1, social: 0, updates: 0, forums: 0 },
    } as never);
    vi.mocked(api.briefing).mockResolvedValue(mockBriefing as never);
    vi.mocked(api.regenerateBriefing).mockResolvedValue(mockBriefing as never);
    vi.mocked(api.accounts).mockResolvedValue(mockAccounts as never);
    vi.mocked(api.tasks).mockResolvedValue(mockTasks as never);
    vi.mocked(api.health).mockResolvedValue({ status: 'ok', ai: 'ready' });
  });

  afterEach(() => {
    cleanup();
  });

  it('renders the icon rail and local-first status', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );
    // The primary navigation now exposes every capability with a real label.
    const nav = await screen.findByRole('navigation', { name: /sections/i });
    for (const label of [
      'Inbox', 'All Mail', 'Important', 'Needs Reply', 'Later',
      'Overview', 'Tasks', 'Deadlines', 'Accounts', 'Settings',
    ]) {
      expect(within(nav).getByRole('button', { name: new RegExp(`^${label}`) })).toBeInTheDocument();
    }
    // Service status is reported as text, not a bare coloured dot.
    expect(await screen.findByText('Local AI ready')).toBeInTheDocument();
    expect(screen.getByText('Gmail connected')).toBeInTheDocument();
  }, 15000);

  it('renders briefing metrics and top attention items on Overview', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    // Mail is the default page now; Overview is a secondary surface.
    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    fireEvent.click(screen.getByRole('button', { name: 'Overview' }));

    await screen.findByText('One payment failed. Tech newsletter received.', {}, { timeout: 8000 });

    // Scope to the page: the sidebar now also carries an "Inbox" label.
    const main = screen.getByRole('main');
    expect(within(main).getByText('Inbox')).toBeInTheDocument();
    expect(within(main).getByText('Important')).toBeInTheDocument();
    expect(within(main).getByText('Deadlines')).toBeInTheDocument();
    expect(within(main).getByText('Needs attention')).toBeInTheDocument();
  }, 15000);

  it('opens Mail workspace by default and navigates via the rail', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    // Default landing page is the Mattered-style mail workspace
    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    expect(screen.getByRole('tab', { name: /Promotions/ })).toBeInTheDocument();
    expect(screen.getByRole('searchbox', { name: 'Search all mail' })).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('Payment failed - action required today')).toBeInTheDocument();
    });

    // Rail navigation to other surfaces still works
    fireEvent.click(screen.getByRole('button', { name: 'Overview' }));
    await screen.findByText('One payment failed. Tech newsletter received.', {}, { timeout: 8000 });
    const nav = screen.getByRole('navigation', { name: /sections/i });
    fireEvent.click(within(nav).getByRole('button', { name: /^Inbox/ }));
    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
  }, 15000);

  it('uses high-priority email analysis when the briefing has no attention items', async () => {
    vi.mocked(api.briefing).mockResolvedValue({
      ...mockBriefing,
      top_attention_items: [],
      deadlines: [],
    } as never);
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    fireEvent.click(screen.getByRole('button', { name: 'Overview' }));

    expect(await screen.findByText('Payment failed - action required today', {}, { timeout: 8000 })).toBeInTheDocument();
  }, 15000);

  it('sync-all calls sync once per connected account in All-accounts mode', async () => {
    vi.mocked(api.accounts).mockResolvedValue([
      { ...mockAccounts[0] },
      {
        id: 'gmail_second',
        provider: 'gmail',
        email_address: 'second@gmail.com',
        display_name: 'Second',
        connection_status: 'connected',
        last_sync_at: '2026-08-14T09:00:00Z',
      },
    ] as never);
    vi.mocked(api.syncAccount).mockResolvedValue({ imported: 1, skipped_duplicates: 0 } as never);
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    // Two accounts => the account selector appears; both queries settled.
    await screen.findByRole('combobox', { name: 'Filter by account' }, { timeout: 8000 });
    fireEvent.click(screen.getByRole('button', { name: 'Sync Gmail' }));
    await waitFor(() => {
      const ids = vi.mocked(api.syncAccount).mock.calls.map(call => call[0]);
      expect(ids).toContain('gmail_user');
      expect(ids).toContain('gmail_second');
    });
  }, 15000);

  it('disables Sync while a sync is running so clicks cannot stack', async () => {
    vi.mocked(api.syncAccount).mockImplementation(
      () => new Promise(() => {}) as never,
    );
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    // Accounts must be loaded or the sync targets resolve empty.
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Sync Gmail' }).getAttribute('title')).toMatch(/Last sync/);
    });
    const syncButton = screen.getByRole('button', { name: 'Sync Gmail' });
    fireEvent.click(syncButton);
    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Sync Gmail' })).toBeDisabled();
    });
    // A second click on the disabled button starts nothing new.
    fireEvent.click(screen.getByRole('button', { name: 'Sync Gmail' }));
    expect(vi.mocked(api.syncAccount)).toHaveBeenCalledTimes(1);
  }, 15000);

  it('shows which account failed without hiding the successful one', async () => {
    vi.mocked(api.accounts).mockResolvedValue([
      { ...mockAccounts[0] },
      {
        id: 'gmail_second',
        provider: 'gmail',
        email_address: 'second@gmail.com',
        display_name: 'Second',
        connection_status: 'connected',
        last_sync_at: '2026-08-14T09:00:00Z',
      },
    ] as never);
    vi.mocked(api.syncAccount).mockImplementation(((id: string) =>
      id === 'gmail_second'
        ? Promise.reject(new Error('quota exceeded'))
        : Promise.resolve({ imported: 2, skipped_duplicates: 0 })) as never);
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    await screen.findByRole('combobox', { name: 'Filter by account' }, { timeout: 8000 });
    fireEvent.click(screen.getByRole('button', { name: 'Sync Gmail' }));
    await screen.findByRole('alert', { timeout: 8000 });
    expect(screen.getByText(/Sync failed for/)).toBeInTheDocument();
    // "Second" appears in the account selector AND in the failure line.
    expect(screen.getAllByText(/Second/).length).toBeGreaterThanOrEqual(2);
  }, 15000);

  it('renders exactly one h1 on every top-level page and supports Ctrl+1..6 shortcuts', async () => {
    render(
      <ThemeProvider>
        <QueryClientProvider client={queryClient}>
          <App />
        </QueryClientProvider>
      </ThemeProvider>
    );

    const routes: [string, string][] = [
      ['1', 'Overview'],
      ['2', 'Mail'],
      ['3', 'Tasks'],
      ['4', 'Deadlines'],
      ['5', 'Accounts'],
      ['6', 'Settings'],
    ];

    for (const [digit, expectedTitle] of routes) {
      fireEvent.keyDown(document, { key: digit, ctrlKey: true });
      await waitFor(() => {
        const h1s = screen.getAllByRole('heading', { level: 1 });
        expect(h1s).toHaveLength(1);
        expect(h1s[0]).toHaveTextContent(expectedTitle);
      });
    }
  });

  it('opens and closes the keyboard shortcuts dialog via ? and Escape', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    expect(screen.queryByRole('dialog', { name: 'Keyboard shortcuts' })).not.toBeInTheDocument();

    fireEvent.keyDown(document, { key: '?' });
    expect(await screen.findByRole('dialog', { name: 'Keyboard shortcuts' })).toBeInTheDocument();
    expect(screen.getByText('Focus global search')).toBeInTheDocument();

    fireEvent.keyDown(document, { key: 'Escape' });
    await waitFor(() => {
      expect(screen.queryByRole('dialog', { name: 'Keyboard shortcuts' })).not.toBeInTheDocument();
    });

    // Also discoverable via the header button
    fireEvent.click(screen.getByRole('button', { name: 'Keyboard shortcuts' }));
    expect(await screen.findByRole('dialog', { name: 'Keyboard shortcuts' })).toBeInTheDocument();
  });

  it('switches between Inbox and All Mail via the pane scope switcher', async () => {
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    );

    await screen.findByRole('tab', { name: /Primary/ }, { timeout: 8000 });
    const scopeTabs = screen.getByRole('tablist', { name: 'Mailbox scope' });
    const allMailTab = within(scopeTabs).getByRole('tab', { name: 'All Mail' });
    const inboxTab = within(scopeTabs).getByRole('tab', { name: 'Inbox' });

    fireEvent.click(allMailTab);
    await waitFor(() => {
      expect(allMailTab).toHaveAttribute('aria-selected', 'true');
      expect(screen.getByRole('tab', { name: 'Sent' })).toBeInTheDocument();
      expect(screen.getByRole('tab', { name: 'Archived' })).toBeInTheDocument();
    });

    fireEvent.click(inboxTab);
    await waitFor(() => {
      expect(inboxTab).toHaveAttribute('aria-selected', 'true');
      expect(screen.getByRole('tab', { name: /Primary/ })).toBeInTheDocument();
    });
  }, 15000);
});