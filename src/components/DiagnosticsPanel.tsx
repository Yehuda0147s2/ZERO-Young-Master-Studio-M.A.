import React, {useState} from 'react';
import {AlertCircle, CheckCircle2, RefreshCw, ShieldCheck, Wrench} from 'lucide-react';
import type {CliRunEntry, StudioSnapshot} from '../types';

interface DiagnosticsPanelProps {
  snapshot: StudioSnapshot | null;
  busy?: boolean;
  onExecuteCli?: (command: string) => Promise<CliRunEntry | null>;
}

export function DiagnosticsPanel({snapshot, busy = false, onExecuteCli}: DiagnosticsPanelProps) {
  const [remoteUrl, setRemoteUrl] = useState('');
  const [remoteModel, setRemoteModel] = useState('');
  const [configMsg, setConfigMsg] = useState<string | null>(null);
  const [qaProjectId, setQaProjectId] = useState('');
  const [repairReport, setRepairReport] = useState<string | null>(null);

  if (!snapshot) {
    return (
      <div className="border border-slate-800 bg-slate-900/80 p-8 text-sm text-slate-400">
        Loading system diagnostics and provider catalog...
      </div>
    );
  }

  const activeProvider = snapshot.providerStatus?.active_provider ?? 'ollama';
  const catalog = snapshot.providersCatalog;
  const targetPid = qaProjectId || snapshot.projects[0]?.project_id || '';

  const handleSwitchProvider = async (provider: string) => {
    if (!onExecuteCli) return;
    setConfigMsg(null);
    await onExecuteCli(`zero ai provider set ${provider}`);
  };

  const handleSaveRemoteOllama = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!onExecuteCli) return;
    const args: string[] = ['zero ollama remote configure'];
    if (remoteUrl.trim()) {
      args.push(`--url "${remoteUrl.trim().replace(/"/g, '')}"`);
    }
    if (remoteModel.trim()) {
      args.push(`--model "${remoteModel.trim().replace(/"/g, '')}"`);
    }
    if (args.length === 1) {
      setConfigMsg('Enter a Remote Ollama URL or model name to update.');
      return;
    }
    setConfigMsg(null);
    await onExecuteCli(args.join(' '));
    setConfigMsg('Remote Ollama settings updated via CLI.');
  };

  const handleRunQualityAudit = async () => {
    if (!onExecuteCli) return;
    setRepairReport(null);
    const cmd = targetPid ? `zero --json quality audit --project ${targetPid}` : 'zero --json quality audit';
    const res = await onExecuteCli(cmd);
    if (res?.stdout) {
      try {
        const data = JSON.parse(res.stdout) as {audit_id?: string; passed?: boolean; checks?: Array<{ok: boolean}>};
        setRepairReport(
          `Audit ${data.audit_id ?? ''} completed: ${data.passed ? 'PASSED' : 'ISSUES FOUND'} (${data.checks?.length ?? 0} checks)`
        );
      } catch {
        setRepairReport('Quality audit completed.');
      }
    }
  };

  const handleBackupAndRepair = async () => {
    if (!onExecuteCli || !targetPid) return;
    setRepairReport(null);
    const res = await onExecuteCli(`zero --json quality repair ${targetPid}`);
    if (res?.stdout) {
      try {
        const data = JSON.parse(res.stdout) as {
          backup_path?: string;
          retest_passed?: boolean;
          repairs_applied?: Array<{target: string}>;
        };
        setRepairReport(
          `Backup saved (${data.backup_path ?? 'backups/'}), repaired ${data.repairs_applied?.length ?? 0} item(s), post-repair retest: ${
            data.retest_passed ? 'PASS' : 'FAIL'
          }`
        );
      } catch {
        setRepairReport('Backup and repair run completed.');
      }
    }
  };

  return (
    <section className="space-y-6" aria-label="Providers Ecosystem, Quality Control Center, and Diagnostics">
      {/* 1. Unified Open-Source Provider Ecosystem (9 Categories) */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              Open-Source Ecosystem Providers ({catalog?.category_count ?? 9} Categories ·{' '}
              {catalog?.ready_count ?? 0}/{catalog?.provider_count ?? 0} Ready)
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Honest local binary/network probes with explicit separation between OSS source code licenses and model weight terms. Never auto-downloads weights.
            </p>
          </div>
          <button
            type="button"
            disabled={busy || !onExecuteCli}
            onClick={() => void onExecuteCli?.('zero --json providers catalog --probe')}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-slate-800 border border-slate-600 text-slate-100 hover:border-amber-400 disabled:opacity-50"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            Probe All Providers
          </button>
        </div>

        <div className="overflow-x-auto border border-slate-800">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/60">
                <th className="py-2.5 px-3 font-medium">Category</th>
                <th className="py-2.5 px-3 font-medium">Provider &amp; Availability</th>
                <th className="py-2.5 px-3 font-medium">Status</th>
                <th className="py-2.5 px-3 font-medium">Code License</th>
                <th className="py-2.5 px-3 font-medium">Model Weight License</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {(catalog?.providers ?? []).map((p) => (
                <tr key={p.provider_id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 px-3 font-mono text-amber-400 uppercase whitespace-nowrap">{p.category}</td>
                  <td className="py-2.5 px-3">
                    <div className="font-medium text-slate-100">{p.provider_name}</div>
                    <div className="text-[11px] font-mono text-slate-400">{p.model_availability}</div>
                  </td>
                  <td className="py-2.5 px-3 font-mono whitespace-nowrap">
                    <span
                      className={
                        p.compatibility_status === 'READY'
                          ? 'text-emerald-400'
                          : p.compatibility_status === 'BUILTIN_CUE_FALLBACK'
                          ? 'text-amber-300'
                          : 'text-slate-400'
                      }
                    >
                      {p.compatibility_status}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono text-slate-300">{p.code_license}</td>
                  <td className="py-2.5 px-3 text-slate-400">{p.weight_license}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 2. LLM Endpoint Controls */}
      <div className="border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">AI Provider Runtime Controls</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Dual Ollama (Remote Primary + Local Experimental) and llama.cpp GGUF backend routing. Bearer tokens use environment variables only.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {(['remote-ollama', 'local-ollama', 'llama.cpp'] as const).map((prov) => {
              const isCurrent =
                (prov === 'remote-ollama' &&
                  activeProvider === 'ollama' &&
                  snapshot.providerStatus?.active_endpoint === 'remote') ||
                (prov === 'local-ollama' &&
                  activeProvider === 'ollama' &&
                  snapshot.providerStatus?.active_endpoint === 'local') ||
                activeProvider === prov;
              return (
                <button
                  key={prov}
                  type="button"
                  disabled={busy}
                  onClick={() => void handleSwitchProvider(prov)}
                  className={`px-3 py-1.5 text-xs font-mono border transition-colors ${
                    isCurrent
                      ? 'bg-amber-500 text-slate-950 border-amber-400 font-semibold'
                      : 'bg-slate-950 text-slate-300 border-slate-700 hover:border-amber-400'
                  }`}
                >
                  {prov}
                </button>
              );
            })}
          </div>
        </div>

        <form onSubmit={(e) => void handleSaveRemoteOllama(e)} className="mt-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-6">
            <label htmlFor="remote-ollama-url" className="block text-xs font-medium text-slate-300 mb-1.5">
              Remote Ollama Endpoint URL
            </label>
            <input
              id="remote-ollama-url"
              type="text"
              value={remoteUrl}
              onChange={(e) => setRemoteUrl(e.target.value)}
              placeholder={snapshot.providerStatus?.providers?.ollama_remote?.base_url || 'http://192.168.1.50:11434'}
              className="w-full px-3 py-2 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-4">
            <label htmlFor="remote-ollama-model" className="block text-xs font-medium text-slate-300 mb-1.5">
              Default Model Name
            </label>
            <input
              id="remote-ollama-model"
              type="text"
              value={remoteModel}
              onChange={(e) => setRemoteModel(e.target.value)}
              placeholder="qwen2.5:7b"
              className="w-full px-3 py-2 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-600 text-slate-100 hover:border-amber-400 disabled:opacity-50"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              Apply
            </button>
          </div>
        </form>
        {configMsg && <p className="mt-2 text-xs font-mono text-amber-400">{configMsg}</p>}
      </div>

      {/* 3. ZeroQualityCenter & Backup-Before-Repair */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-emerald-400" aria-hidden="true" />
              Automated Quality Control Center &amp; Safe Repair
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Audits SQLite integrity, glTF 2.0 nodes, WAV loudness/clipping, SMF MIDI headers, animation clip contracts, shared timelines, and MP4 renders. Always snapshots backups before repair and retests afterward.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Target Project for Quality Audit"
              value={targetPid}
              onChange={(e) => setQaProjectId(e.target.value)}
              className="px-2.5 py-1.5 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-200"
            >
              <option value="">System Only</option>
              {snapshot.projects.map((p) => (
                <option key={p.project_id} value={p.project_id}>
                  {p.project_id}
                </option>
              ))}
            </select>
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRunQualityAudit()}
              className="px-3 py-1.5 text-xs font-semibold bg-slate-800 border border-slate-600 text-slate-100 hover:border-amber-400 disabled:opacity-50"
            >
              Run Quality Audit
            </button>
            <button
              type="button"
              disabled={busy || !targetPid}
              onClick={() => void handleBackupAndRepair()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
            >
              <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
              Backup &amp; Repair + Retest
            </button>
          </div>
        </div>

        {repairReport && <p className="text-xs font-mono text-emerald-400">{repairReport}</p>}

        {(snapshot.qualityAudits ?? []).length > 0 && (
          <div className="overflow-x-auto border border-slate-800">
            <table className="w-full text-left border-collapse text-xs font-mono">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/60">
                  <th className="py-2 px-3">Audit ID</th>
                  <th className="py-2 px-3">Scope / Project</th>
                  <th className="py-2 px-3">Result</th>
                  <th className="py-2 px-3">Checks</th>
                  <th className="py-2 px-3">Backup / Retest</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {(snapshot.qualityAudits ?? []).slice(0, 8).map((a) => (
                  <tr key={a.audit_id}>
                    <td className="py-2 px-3 text-amber-400">{a.audit_id}</td>
                    <td className="py-2 px-3 text-slate-200">{a.project_id || a.scope}</td>
                    <td className="py-2 px-3">
                      <span className={a.passed ? 'text-emerald-400' : 'text-red-400'}>
                        {a.passed ? 'PASS' : 'FAIL'}
                      </span>
                    </td>
                    <td className="py-2 px-3 text-slate-400">
                      {a.checks.filter((c) => c.ok).length}/{a.checks.length} passed
                    </td>
                    <td className="py-2 px-3 text-slate-300">
                      {a.backup_path ? `${a.backup_path.split('/').pop()} · retest=${a.retest_passed ? 'PASS' : 'FAIL'}` : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* 4. Doctor & Toolchain */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="border border-slate-800 bg-slate-900/80 p-5">
          <h2 className="text-base font-semibold text-slate-100">ZERO Doctor Checks</h2>
          <ul className="mt-4 divide-y divide-slate-800/80 text-sm">
            {snapshot.doctor.checks.map((c) => (
              <li key={c.name} className="py-2.5 flex items-center justify-between gap-4">
                <div className="flex items-center gap-2">
                  {c.ok ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" aria-hidden="true" />
                  ) : (
                    <AlertCircle className="w-4 h-4 text-red-400 shrink-0" aria-hidden="true" />
                  )}
                  <span className="font-mono text-xs text-slate-200">{c.name}</span>
                </div>
                <span className="font-mono text-xs text-slate-400 truncate max-w-xs">{c.detail}</span>
              </li>
            ))}
          </ul>
        </div>

        <div className="border border-slate-800 bg-slate-900/80 p-5">
          <h2 className="text-base font-semibold text-slate-100">Toolchain &amp; Codebase Inspection</h2>
          <div className="mt-3 text-xs text-slate-300 font-mono pb-3 border-b border-slate-800 space-y-1">
            <div>
              Python Modules: {snapshot.inspect.python_files} · Lines: {snapshot.inspect.total_python_lines} · Git:{' '}
              {snapshot.inspect.git_available ? 'connected' : 'not initialized'} · Syntax Errors:{' '}
              {snapshot.inspect.syntax_errors.length}
            </div>
            {snapshot.aiStatus && (
              <div className="text-slate-400">
                Local GGUF: {snapshot.aiStatus.runtime.backend} (
                {snapshot.aiStatus.runtime.available ? snapshot.aiStatus.runtime.mode : 'unavailable'}) · Models:{' '}
                {snapshot.aiStatus.models_registered} registered · Tools: {snapshot.inspect.registered_tools ?? 0}
              </div>
            )}
          </div>
          <dl className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs font-mono">
            {Object.entries(snapshot.doctor.tools).map(([tool, status]) => (
              <div key={tool} className="flex items-center justify-between gap-2 py-1 border-b border-slate-800/50">
                <dt className="text-slate-400">{tool}</dt>
                <dd className="text-slate-200 truncate">{status}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>

      {/* 5. SQLite System Logs */}
      <div className="border border-slate-800 bg-slate-900/80">
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100">SQLite System Logs</h3>
          <span className="text-xs font-mono text-slate-400 tabular-nums">{snapshot.logs.length} entries</span>
        </div>
        <div className="max-h-72 overflow-y-auto divide-y divide-slate-800/70 font-mono text-xs">
          {snapshot.logs.map((entry) => (
            <div key={entry.log_id} className="px-5 py-2 flex flex-wrap gap-3 items-baseline">
              <span className="text-slate-500 tabular-nums shrink-0">
                {new Date(entry.timestamp).toLocaleTimeString()}
              </span>
              <span
                className={
                  entry.level === 'ERROR'
                    ? 'text-red-400 shrink-0'
                    : entry.level === 'WARNING'
                    ? 'text-amber-400 shrink-0'
                    : 'text-emerald-400 shrink-0'
                }
              >
                {entry.level}
              </span>
              <span className="text-amber-300 shrink-0">{entry.component}</span>
              <span className="text-slate-200">{entry.message}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
