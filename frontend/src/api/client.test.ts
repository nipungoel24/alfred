import { beforeEach, describe, expect, it, vi } from 'vitest';

const invoke = vi.fn();

vi.mock('@tauri-apps/api/core', () => ({
  invoke,
}));

describe('api client bootstrap', () => {
  beforeEach(() => {
    vi.resetModules();
    invoke.mockReset();
    delete (window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__;
  });

  it('calls await_backend_ready in packaged Tauri mode', async () => {
    (window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__ = {};
    invoke.mockResolvedValue({ port: 49152, token: 'runtime-token' });

    const { apiBase, initApi } = await import('./client');
    await initApi();

    expect(apiBase()).toBe('http://127.0.0.1:49152');
    expect(invoke).toHaveBeenCalledWith('await_backend_ready');
  });

  it('throws when await_backend_ready fails', async () => {
    (window as unknown as { __TAURI_INTERNALS__?: unknown }).__TAURI_INTERNALS__ = {};
    invoke.mockRejectedValue(new Error('sidecar exited'));

    const { initApi } = await import('./client');
    await expect(initApi()).rejects.toThrow('sidecar exited');
  });

  it('uses dev URL in browser mode', async () => {
    const { apiBase, initApi } = await import('./client');
    await initApi();

    expect(apiBase()).toContain('127.0.0.1');
    expect(invoke).not.toHaveBeenCalled();
  });

  it('sets JSON Content-Type header automatically for string request bodies', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(
      async () => new Response(JSON.stringify([]), { status: 200, headers: { 'Content-Type': 'application/json' } }),
    );
    try {
      const { api } = await import('./client');
      await api('/api/emails/search', {
        method: 'POST',
        body: JSON.stringify({ free_text: ['board'] }),
      });
      await api('/api/tasks/t1', {
        method: 'PATCH',
        body: JSON.stringify({ priority: 'high' }),
      });
      expect(fetchSpy).toHaveBeenCalledTimes(2);
      const postHeaders = fetchSpy.mock.calls[0]?.[1]?.headers as Headers;
      const patchHeaders = fetchSpy.mock.calls[1]?.[1]?.headers as Headers;
      expect(postHeaders.get('Content-Type')).toBe('application/json');
      expect(patchHeaders.get('Content-Type')).toBe('application/json');
    } finally {
      fetchSpy.mockRestore();
    }
  });
});
