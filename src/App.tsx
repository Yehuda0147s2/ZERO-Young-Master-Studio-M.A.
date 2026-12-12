import {useCallback, useEffect, useState} from 'react';
import {AgentsPanel} from './components/AgentsPanel';
import {AuthGate} from './components/AuthGate';
import {CommandCenterPanel} from './components/CommandCenterPanel';
import {DiagnosticsPanel} from './components/DiagnosticsPanel';
import {MediaLearningPanel} from './components/MediaLearningPanel';
import {Studio3DViewport} from './components/Studio3DViewport';
import {TerminalConsole} from './components/TerminalConsole';
import type {CliRunEntry, ProjectRecord, StudioSnapshot, TaskRecord} from './types';

type ActiveTab = 'command' | 'studio3d' | 'agents' | 'media' | 'diagnostics' | 'terminal';

const TABS: Array<{id: ActiveTab; label: string}> = [
  {id: 'command', label: 'Command Center'},
  {id: 'studio3d', label: '3D & Arch Pro'},
  {id: 'agents', label: 'Agents (25)'},
  {id: 'media', label: 'Media & Learn'},
  {id: 'diagnostics', label: 'Providers & QA'},
  {id: 'terminal', label: 'Terminal'},
];

export default function App() {
  const [activeTab, setActiveTab] = useState<ActiveTab>('command');
  const [snapshot, setSnapshot] = useState<StudioSnapshot | null>(null);
  const [entries, setEntries] = useState<CliRunEntry[]>([]);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Session token kept strictly in React memory (never localStorage/sessionStorage).
  const [authToken, setAuthToken] = useState<string | null>(null);
  const [authState, setAuthState] = useState<{
    checked: boolean;
    authenticated: boolean;
    setupRequired: boolean;
    envConfigured: boolean;
  }>({
    checked: false,
    authenticated: false,
    setupRequired: false,
    envConfigured: false,
  });

  const apiFetch = useCallback(
    async (input: string, init: RequestInit = {}): Promise<Response> => {
      const headers = new Headers(init.headers);
      if (authToken) {
        headers.set('Authorization', `Bearer ${authToken}`);
      }
      return fetch(input, {
        ...init,
        headers,
        credentials: 'same-origin',
      });
    },
    [authToken]
  );

  const checkAuthStatus = useCallback(async () => {
    try {
      const res = await apiFetch('/api/auth/status');
      if (!res.ok) {
        throw new Error(`Auth check HTTP ${res.status}`);
      }
      const data = (await res.json()) as {
        authenticated: boolean;
        setupRequired: boolean;
        envConfigured: boolean;
      };
      setAuthState({
        checked: true,
        authenticated: Boolean(data.authenticated),
        setupRequired: Boolean(data.setupRequired),
        envConfigured: Boolean(data.envConfigured),
      });
    } catch (err: unknown) {
      setAuthState((prev) => ({...prev, checked: true}));
      setLoadError(err instanceof Error ? err.message : 'Unable to reach ZERO CLI bridge.');
    }
  }, [apiFetch]);

  useEffect(() => {
    void checkAuthStatus();
  }, [checkAuthStatus]);

  const refreshSnapshot = useCallback(async () => {
    if (!authState.authenticated && !authToken) return;
    try {
      const res = await apiFetch('/api/snapshot');
      if (res.status === 401) {
        setAuthToken(null);
        setAuthState((prev) => ({...prev, authenticated: false}));
        return;
      }
      if (!res.ok) {
        throw new Error(`Snapshot HTTP ${res.status}`);
      }
      const data = (await res.json()) as StudioSnapshot;
      setSnapshot(data);
      setLoadError(null);
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : 'Unable to reach ZERO CLI bridge.');
    }
  }, [apiFetch, authState.authenticated, authToken]);

  useEffect(() => {
    if (authState.authenticated || authToken) {
      void refreshSnapshot();
    }
  }, [authState.authenticated, authToken, refreshSnapshot]);

  const handleAuthenticated = (token: string) => {
    setAuthToken(token);
    setAuthState((prev) => ({
      ...prev,
      checked: true,
      authenticated: true,
      setupRequired: false,
    }));
    setLoadError(null);
  };

  const handleLockStudio = async () => {
    await apiFetch('/api/auth/logout', {method: 'POST'});
    setAuthToken(null);
    setSnapshot(null);
    setAuthState((prev) => ({...prev, authenticated: false}));
  };

  const executeCli = useCallback(
    async (command: string): Promise<CliRunEntry | null> => {
      setBusy(true);
      try {
        const res = await apiFetch('/api/cli', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({command}),
        });
        if (res.status === 401) {
          setAuthToken(null);
          setAuthState((prev) => ({...prev, authenticated: false}));
          return null;
        }
        const payload = (await res.json()) as {
          ok: boolean;
          exitCode: number;
          stdout: string;
          stderr: string;
          durationMs: number;
          command: string;
        };
        const entry: CliRunEntry = {
          id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
          command: payload.command || command,
          ok: payload.ok,
          exitCode: payload.exitCode,
          stdout: payload.stdout,
          stderr: payload.stderr,
          durationMs: payload.durationMs,
          timestamp: new Date().toISOString(),
        };
        setEntries((prev) => [entry, ...prev]);
        await refreshSnapshot();
        return entry;
      } finally {
        setBusy(false);
      }
    },
    [apiFetch, refreshSnapshot]
  );

  const handleRunTestSuite = async () => {
    setActiveTab('terminal');
    await executeCli('zero evolution test');
  };

  const handleRestMutation = async (url: string, body: Record<string, unknown>): Promise<void> => {
    setBusy(true);
    try {
      const res = await apiFetch(url, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      });
      if (res.status === 401) {
        setAuthToken(null);
        setAuthState((prev) => ({...prev, authenticated: false}));
        return;
      }
      if (!res.ok) {
        let message = `Request failed (HTTP ${res.status})`;
        try {
          const payload = (await res.json()) as {error?: string};
          if (payload.error) message = payload.error;
        } catch {
          // ignore JSON parse fallback
        }
        setLoadError(message);
        return;
      }
      setLoadError(null);
      await refreshSnapshot();
    } catch (err: unknown) {
      setLoadError(err instanceof Error ? err.message : 'Request failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRunAgent = async (agentId: string) => {
    await handleRestMutation(`/api/agents/${encodeURIComponent(agentId)}/run`, {});
  };

  const handleExportGltf = async (): Promise<string | null> => {
    const entry = await executeCli('zero --json world export --name studio_hq.gltf');
    if (!entry || !entry.ok) return null;
    try {
      const parsed = JSON.parse(entry.stdout) as {path?: string};
      return parsed.path ?? null;
    } catch {
      return null;
    }
  };

  const handleCreateProject = async (title: string, objective: string) => {
    await handleRestMutation('/api/projects', {title, objective});
  };

  const handleRunProject = async (projectId: string) => {
    await handleRestMutation(`/api/projects/${encodeURIComponent(projectId)}/run`, {});
  };

  const handleInspectProject = async (
    projectId: string
  ): Promise<{project: ProjectRecord; tasks: TaskRecord[]} | null> => {
    const res = await apiFetch(`/api/projects/${encodeURIComponent(projectId)}`);
    if (res.status === 401) {
      setAuthToken(null);
      setAuthState((prev) => ({...prev, authenticated: false}));
      return null;
    }
    if (!res.ok) return null;
    return (await res.json()) as {project: ProjectRecord; tasks: TaskRecord[]};
  };

  const handleFetchArtifactText = async (relPath: string): Promise<string> => {
    const res = await apiFetch(`/api/artifact?path=${encodeURIComponent(relPath)}`);
    if (res.status === 401) {
      setAuthToken(null);
      setAuthState((prev) => ({...prev, authenticated: false}));
      return 'Session expired. Unlock ZERO Studio to inspect artifacts.';
    }
    return res.ok ? await res.text() : `Unable to load ${relPath} (HTTP ${res.status})`;
  };

  const handleSendEcho = async (sender: string, receiver: string, content: string) => {
    const safeContent = content.replace(/"/g, "'");
    await executeCli(`zero echo send --from ${sender} --to ${receiver} --content "${safeContent}"`);
  };

  if (!authState.checked) {
    return (
      <div className="min-h-screen bg-slate-950 text-slate-300 flex items-center justify-center text-xs font-mono">
        Verifying ZERO Studio bridge session...
      </div>
    );
  }

  if (!authState.authenticated && !authToken) {
    return (
      <AuthGate
        setupRequired={authState.setupRequired}
        envConfigured={authState.envConfigured}
        onAuthenticated={handleAuthenticated}
      />
    );
  }

  const enrichedProjects = snapshot?.projectsEnriched ?? snapshot?.projects ?? [];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-950 sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-2.5 md:py-4 flex items-center justify-between gap-3 md:gap-6">
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              setActiveTab('command');
            }}
            className="text-sm sm:text-lg font-bold tracking-tight text-slate-50 font-display truncate min-w-0 md:shrink-0"
          >
            ZERO — YOUNG MASTER STUDIO
          </a>

          <nav aria-label="Primary Sections" className="hidden md:flex items-center gap-5">
            {TABS.map((tab) => {
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`text-sm font-medium pb-1 border-b-2 transition-colors whitespace-nowrap shrink-0 ${
                    active
                      ? 'text-amber-400 border-amber-400'
                      : 'text-slate-400 border-transparent hover:text-slate-100'
                  }`}
                >
                  {tab.label}
                </button>
              );
            })}
          </nav>

          <div className="shrink-0 flex items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRunTestSuite()}
              className="px-3 sm:px-4 py-1.5 sm:py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              Run All Tests
            </button>
            <button
              type="button"
              onClick={() => void handleLockStudio()}
              className="px-2.5 py-1.5 sm:py-2 text-xs font-medium border border-slate-700 text-slate-300 hover:border-slate-500 hover:text-slate-100 whitespace-nowrap shrink-0"
            >
              Lock
            </button>
          </div>
        </div>

        <nav
          aria-label="Mobile Sections"
          className="md:hidden border-t border-slate-800 px-4 py-1.5 flex items-center gap-2 overflow-x-auto"
        >
          {TABS.map((tab) => {
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`px-2.5 py-1 text-xs font-medium whitespace-nowrap shrink-0 ${
                  active ? 'text-amber-400 bg-slate-900' : 'text-slate-400'
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>
      </header>

      <main id="top" className="max-w-7xl mx-auto px-4 sm:px-6 py-5 sm:py-6 space-y-5">
        <div className="flex flex-wrap items-baseline justify-between gap-4 border-b border-slate-800/80 pb-4">
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-50 tracking-tight">
              ZERO 2.0 Autonomous Creative Ecosystem
            </h1>
            <p className="text-xs sm:text-sm text-slate-400 mt-1">
              14-Stage Director · 25-Agent Workforce · 10 3D Templates &amp; Architecture Pro · MIDI/WAV &amp; Shorts 2.0 · Open-Source QA
            </p>
          </div>
          <p className="text-xs font-mono text-slate-400 tabular-nums">
            v{snapshot?.status.version ?? '2.0.1'} · {snapshot?.workforce?.device_profile ?? 'DESKTOP'} ·{' '}
            {snapshot?.providerStatus?.active_provider ?? 'ollama'}
          </p>
        </div>

        {loadError && (
          <div role="alert" className="border border-red-800 bg-red-950/50 px-4 py-3 text-sm text-red-200">
            {loadError}
          </div>
        )}

        {activeTab === 'command' && (
          <CommandCenterPanel
            directorRuns={snapshot?.directorRuns ?? []}
            projects={enrichedProjects}
            sceneTemplates={snapshot?.sceneTemplates ?? []}
            busy={busy}
            onExecuteCli={executeCli}
            onCreateProject={handleCreateProject}
            onRunProject={handleRunProject}
            onInspectProject={handleInspectProject}
            onFetchArtifactText={handleFetchArtifactText}
          />
        )}

        {activeTab === 'studio3d' && (
          <Studio3DViewport
            agents={snapshot?.agents ?? []}
            messages={snapshot?.messages ?? []}
            worldRooms={snapshot?.worldStatus?.headquarters_rooms}
            youngMaster={snapshot?.worldStatus?.permanent_characters?.[0]}
            sceneTemplates={snapshot?.sceneTemplates ?? []}
            assetRegistry={snapshot?.assetRegistry ?? []}
            busy={busy}
            onRunAgent={handleRunAgent}
            onExportGltf={handleExportGltf}
            onExecuteCli={executeCli}
          />
        )}

        {activeTab === 'agents' && (
          <AgentsPanel
            agents={snapshot?.agents ?? []}
            workforce={snapshot?.workforce}
            echoStatus={snapshot?.echoStatus ?? null}
            messages={snapshot?.messages ?? []}
            busy={busy}
            onRunAgent={handleRunAgent}
            onSendEcho={handleSendEcho}
          />
        )}

        {activeTab === 'media' && (
          <MediaLearningPanel
            projects={enrichedProjects}
            courses={snapshot?.courses ?? []}
            busy={busy}
            onExecuteCli={executeCli}
          />
        )}

        {activeTab === 'diagnostics' && (
          <DiagnosticsPanel
            snapshot={snapshot}
            busy={busy}
            onExecuteCli={executeCli}
          />
        )}

        {activeTab === 'terminal' && (
          <TerminalConsole
            entries={entries}
            running={busy}
            snapshot={snapshot}
            onExecute={async (cmd) => {
              await executeCli(cmd);
            }}
            onClear={() => setEntries([])}
          />
        )}
      </main>
    </div>
  );
}
