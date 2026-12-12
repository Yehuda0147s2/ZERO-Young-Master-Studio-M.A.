import React, {useState} from 'react';
import {CornerDownLeft, Terminal, Trash2} from 'lucide-react';
import type {CliRunEntry, StudioSnapshot} from '../types';

interface TerminalConsoleProps {
  entries: CliRunEntry[];
  running: boolean;
  snapshot: StudioSnapshot | null;
  onExecute: (command: string) => Promise<void>;
  onClear: () => void;
}

const PRESET_COMMANDS = [
  'zero status',
  'zero ai providers',
  'zero ollama status',
  'zero ai status',
  'zero memory inspect',
  'zero agents list',
  'zero echo status',
  'zero doctor',
];

export function TerminalConsole({
  entries,
  running,
  snapshot,
  onExecute,
  onClear,
}: TerminalConsoleProps) {
  const [input, setInput] = useState('zero status');

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || running) return;
    await onExecute(input);
  };

  const counts = snapshot?.status.counts ?? {};
  const res = snapshot?.status.resources ?? {};

  return (
    <section className="space-y-6" aria-label="CLI Terminal Console">
      <div className="grid grid-cols-2 lg:grid-cols-4 border border-slate-800 bg-slate-900/70 divide-y lg:divide-y-0 lg:divide-x divide-slate-800">
        <div className="p-4">
          <p className="text-xs text-slate-400">Registered Agents</p>
          <p className="mt-1 text-2xl font-semibold text-slate-50 font-mono tabular-nums">
            {counts.agents ?? 0} / 10
          </p>
        </div>
        <div className="p-4">
          <p className="text-xs text-slate-400">Projects &amp; Tasks</p>
          <p className="mt-1 text-2xl font-semibold text-slate-50 font-mono tabular-nums">
            {counts.projects ?? 0} / {counts.tasks ?? 0}
          </p>
        </div>
        <div className="p-4">
          <p className="text-xs text-slate-400">ECHO Messages</p>
          <p className="mt-1 text-2xl font-semibold text-slate-50 font-mono tabular-nums">
            {counts.messages ?? 0}
          </p>
        </div>
        <div className="p-4">
          <p className="text-xs text-slate-400">Host Resources</p>
          <p className="mt-1 text-sm font-medium text-slate-200 font-mono tabular-nums">
            {res.cpu_cores ?? '-'} cores · {res.ram_available_mb ?? '-'} MB free
          </p>
        </div>
      </div>

      <div className="border border-slate-800 bg-slate-900/80">
        <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 border-b border-slate-800">
          <div className="flex items-center gap-2.5">
            <Terminal className="w-4 h-4 text-amber-400" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">
              Interactive zero CLI Runner
            </h2>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-400">
            <span>Python 3.11+ · Local SQLite</span>
            <button
              type="button"
              onClick={onClear}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:text-white border border-slate-700 hover:border-slate-500 transition-colors whitespace-nowrap shrink-0"
            >
              <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
              Clear Output
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-4 border-b border-slate-800 bg-slate-950/60">
          <label htmlFor="zero-cli-input" className="sr-only">
            Enter zero CLI command
          </label>
          <div className="flex flex-col sm:flex-row gap-3">
            <div className="flex-1 flex items-center gap-2.5 px-3.5 py-2.5 bg-slate-950 border border-slate-700 focus-within:border-amber-400 transition-colors">
              <span className="font-mono text-sm text-amber-400 select-none">$</span>
              <input
                id="zero-cli-input"
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder='zero project create "AI Education"'
                className="w-full bg-transparent text-sm font-mono text-slate-100 placeholder:text-slate-500 focus:outline-none"
                autoComplete="off"
                spellCheck={false}
              />
            </div>
            <button
              type="submit"
              disabled={running}
              className="inline-flex items-center justify-center gap-2 px-5 py-2.5 text-sm font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              <CornerDownLeft className="w-4 h-4" aria-hidden="true" />
              {running ? 'Running...' : 'Execute'}
            </button>
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-xs text-slate-400 mr-1">Quick commands:</span>
            {PRESET_COMMANDS.map((cmd) => (
              <button
                key={cmd}
                type="button"
                disabled={running}
                onClick={() => {
                  setInput(cmd);
                  void onExecute(cmd);
                }}
                className="px-2.5 py-1 text-xs font-mono text-slate-300 bg-slate-900 border border-slate-800 hover:border-amber-400/70 hover:text-amber-300 transition-colors whitespace-nowrap shrink-0"
              >
                {cmd}
              </button>
            ))}
          </div>
        </form>

        <div
          className="p-5 bg-slate-950 min-h-[340px] max-h-[500px] overflow-y-auto space-y-5 font-mono text-xs leading-relaxed"
          data-testid="cli-transcript"
        >
          {entries.length === 0 ? (
            <div className="text-slate-400 py-8">
              <p className="text-slate-200 font-medium">
                Ready for CLI execution.
              </p>
              <p className="mt-1">
                Type any allowlisted <code className="text-amber-400">zero</code> command above or click a preset command to execute directly against the Python engine.
              </p>
            </div>
          ) : (
            entries.map((entry) => (
              <div key={entry.id} className="border-b border-slate-800/80 pb-4 last:border-b-0 last:pb-0">
                <div className="flex flex-wrap items-center justify-between gap-2 text-slate-400 mb-2">
                  <span className="text-amber-400 font-medium">$ {entry.command}</span>
                  <span className="tabular-nums">
                    exit {entry.exitCode} · {entry.durationMs}ms · {new Date(entry.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                {entry.stdout && (
                  <pre className="whitespace-pre-wrap break-words text-slate-100">{entry.stdout}</pre>
                )}
                {entry.stderr && (
                  <pre className="whitespace-pre-wrap break-words text-red-400 mt-1">{entry.stderr}</pre>
                )}
              </div>
            ))
          )}
        </div>
      </div>
    </section>
  );
}
