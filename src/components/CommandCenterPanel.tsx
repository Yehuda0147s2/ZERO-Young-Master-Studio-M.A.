import React, {useMemo, useState} from 'react';
import {
  Archive,
  CheckCircle2,
  Copy,
  Download,
  Eye,
  Film,
  FolderOpen,
  Play,
  Plus,
  RotateCcw,
  Save,
  Search,
  Sparkles,
  Tag,
} from 'lucide-react';
import {
  DIRECTOR_STAGE_LIST,
  YOUNG_MASTER_STYLES,
  computeDirectorCompletionPercent,
  formatStorageBytes,
} from '../lib/studioV2Helpers';
import type {
  CliRunEntry,
  DirectorRunRecord,
  ProjectRecord,
  SceneTemplateSpec,
  TaskRecord,
} from '../types';

interface CommandCenterPanelProps {
  directorRuns: DirectorRunRecord[];
  projects: ProjectRecord[];
  sceneTemplates: SceneTemplateSpec[];
  busy: boolean;
  onExecuteCli: (command: string) => Promise<CliRunEntry | null>;
  onCreateProject: (title: string, objective: string) => Promise<void>;
  onRunProject: (projectId: string) => Promise<void>;
  onInspectProject: (projectId: string) => Promise<{project: ProjectRecord; tasks: TaskRecord[]} | null>;
  onFetchArtifactText?: (relPath: string) => Promise<string>;
}

const DEFAULT_DIRECTOR_PROMPT =
  "ZERO, create today's professional educational video, make Young Master present it, compose the soundtrack, generate three Shorts, and prepare everything for review.";
const HEBREW_LESSON_PROMPT =
  'Create a professional five-minute Hebrew lesson about artificial intelligence with Young Master';

export function CommandCenterPanel({
  directorRuns,
  projects,
  sceneTemplates,
  busy,
  onExecuteCli,
  onCreateProject,
  onRunProject,
  onInspectProject,
  onFetchArtifactText,
}: CommandCenterPanelProps) {
  const [prompt, setPrompt] = useState(DEFAULT_DIRECTOR_PROMPT);
  const [selectedStyle, setSelectedStyle] = useState<string>('');
  const [selectedTemplate, setSelectedTemplate] = useState<string>('');
  const [interruptStage, setInterruptStage] = useState<string>('');
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [previewArtifact, setPreviewArtifact] = useState<{
    path: string;
    ext: string;
    textContent: string | null;
  } | null>(null);

  // Project Management state
  const [searchQuery, setSearchQuery] = useState('');
  const [tagFilter, setTagFilter] = useState('');
  const [showArchived, setShowArchived] = useState(true);
  const [newTitle, setNewTitle] = useState('');
  const [newObjective, setNewObjective] = useState('');
  const [tagInputs, setTagInputs] = useState<Record<string, string>>({});
  const [selectedDetail, setSelectedDetail] = useState<{
    project: ProjectRecord;
    tasks: TaskRecord[];
  } | null>(null);
  const [lifecycleNote, setLifecycleNote] = useState<string | null>(null);

  const activeRun = useMemo(() => {
    if (activeRunId) {
      return directorRuns.find((r) => r.run_id === activeRunId) ?? directorRuns[0] ?? null;
    }
    return directorRuns[0] ?? null;
  }, [activeRunId, directorRuns]);

  const filteredProjects = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const tf = tagFilter.trim().toLowerCase();
    return projects.filter((p) => {
      if (!showArchived && p.archived) return false;
      if (tf && !(p.tags ?? []).some((t) => t.toLowerCase().includes(tf))) return false;
      if (q && !p.title.toLowerCase().includes(q) && !p.objective.toLowerCase().includes(q) && !p.project_id.toLowerCase().includes(q)) {
        return false;
      }
      return true;
    });
  }, [projects, searchQuery, tagFilter, showArchived]);

  const handleLaunchDirector = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = prompt.trim().replace(/"/g, "'");
    if (!clean) return;
    const parts = [`zero --json director run "${clean}"`];
    if (selectedStyle) parts.push(`--style ${selectedStyle}`);
    if (selectedTemplate) parts.push(`--template ${selectedTemplate}`);
    if (interruptStage) parts.push(`--interrupt-after ${interruptStage}`);
    const entry = await onExecuteCli(parts.join(' '));
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as {run_id?: string};
        if (parsed.run_id) setActiveRunId(parsed.run_id);
      } catch {
        // Snapshot refresh already displays latest run
      }
    }
  };

  const handleResumeRun = async (runId: string) => {
    const entry = await onExecuteCli(`zero --json director resume ${runId}`);
    if (entry?.ok) setActiveRunId(runId);
  };

  const handleOpenArtifact = async (relPath: string) => {
    const idx = relPath.lastIndexOf('.');
    const ext = idx >= 0 ? relPath.slice(idx).toLowerCase() : '';
    if (ext === '.mp4' || ext === '.wav' || ext === '.svg') {
      setPreviewArtifact({path: relPath, ext, textContent: null});
      return;
    }
    if (ext === '.mid') {
      setPreviewArtifact({path: relPath, ext, textContent: 'Standard MIDI File (SMF Type 1 binary). Use Download to open in any DAW or sequencer.'});
      return;
    }
    const text = onFetchArtifactText
      ? await onFetchArtifactText(relPath)
      : await (async () => {
          const res = await fetch(`/api/artifact?path=${encodeURIComponent(relPath)}`, {
            credentials: 'same-origin',
          });
          return res.ok ? await res.text() : `Unable to load ${relPath} (HTTP ${res.status})`;
        })();
    setPreviewArtifact({path: relPath, ext, textContent: text});
  };

  const handleInspect = async (pid: string) => {
    const detail = await onInspectProject(pid);
    if (detail) {
      setSelectedDetail(detail);
    }
  };

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    await onCreateProject(newTitle.trim(), newObjective.trim() || newTitle.trim());
    setNewTitle('');
    setNewObjective('');
  };

  const handleAddTag = async (pid: string) => {
    const t = (tagInputs[pid] || '').trim().replace(/"/g, '');
    if (!t) return;
    await onExecuteCli(`zero project tag ${pid} "${t}"`);
    setTagInputs((prev) => ({...prev, [pid]: ''}));
  };

  const handleBackupProject = async (pid: string) => {
    const res = await onExecuteCli(`zero --json project backup ${pid}`);
    if (res?.ok) {
      try {
        const data = JSON.parse(res.stdout) as {backup_path?: string};
        setLifecycleNote(`Saved backup JSON -> ${data.backup_path ?? pid}`);
      } catch {
        setLifecycleNote(`Exported backup bundle for ${pid}`);
      }
    }
  };

  return (
    <section className="space-y-6" aria-label="ZERO Command Center and Autonomous Production Director">
      {/* Hero 1-Click Autonomous Director Prompt */}
      <div className="border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex flex-wrap items-start justify-between gap-3 mb-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100">ZERO Command Center (14-Stage Director)</h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Natural-language request to full project: Research, Script, 3D glTF Scene, Young Master Cues, MIDI/WAV Soundtrack, SRT, 16:9 Master MP4, Multi-Platform Shorts, and Course Pack.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => setPrompt(DEFAULT_DIRECTOR_PROMPT)}
              className="px-2.5 py-1 text-xs font-mono border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
            >
              Daily Master + 3 Shorts
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => setPrompt(HEBREW_LESSON_PROMPT)}
              className="px-2.5 py-1 text-xs font-mono border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
            >
              Hebrew RTL Lesson
            </button>
          </div>
        </div>

        <form onSubmit={(e) => void handleLaunchDirector(e)} className="space-y-3">
          <div>
            <label htmlFor="director-prompt-input" className="block text-xs font-medium text-slate-300 mb-1.5">
              Production Directive
            </label>
            <textarea
              id="director-prompt-input"
              rows={3}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-3">
              <label htmlFor="director-style-select" className="block text-xs text-slate-400 mb-1">
                Young Master Style
              </label>
              <select
                id="director-style-select"
                value={selectedStyle}
                onChange={(e) => setSelectedStyle(e.target.value)}
                className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200 focus:border-amber-400 focus:outline-none"
              >
                <option value="">Auto-detect from request</option>
                {YOUNG_MASTER_STYLES.map((st) => (
                  <option key={st.id} value={st.id}>
                    {st.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-3">
              <label htmlFor="director-template-select" className="block text-xs text-slate-400 mb-1">
                3D World Template
              </label>
              <select
                id="director-template-select"
                value={selectedTemplate}
                onChange={(e) => setSelectedTemplate(e.target.value)}
                className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200 focus:border-amber-400 focus:outline-none"
              >
                <option value="">Auto-select environment</option>
                {sceneTemplates.map((t) => (
                  <option key={t.template_id} value={t.template_id}>
                    {t.name} ({t.category})
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-3">
              <label htmlFor="director-interrupt-select" className="block text-xs text-slate-400 mb-1">
                Checkpoint Test Mode
              </label>
              <select
                id="director-interrupt-select"
                value={interruptStage}
                onChange={(e) => setInterruptStage(e.target.value)}
                className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200 focus:border-amber-400 focus:outline-none"
              >
                <option value="">Run All 14 Stages</option>
                <option value="visual_specifications">Simulate Interrupt After Stage 6</option>
                <option value="music_audio">Simulate Interrupt After Stage 9</option>
              </select>
            </div>

            <div className="md:col-span-3">
              <button
                type="submit"
                disabled={busy}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors"
              >
                <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                {busy ? 'Producing...' : 'Produce Complete Package'}
              </button>
            </div>
          </div>
        </form>
      </div>

      {/* Active / Recent 14-Stage Run Progress & Outputs */}
      {activeRun && (
        <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
            <div>
              <div className="flex items-center gap-3">
                <h3 className="text-sm font-semibold text-slate-100 font-mono">
                  {activeRun.run_id} · {activeRun.project_id}
                </h3>
                <span
                  className={`text-xs font-mono font-semibold ${
                    activeRun.status === 'COMPLETED'
                      ? 'text-emerald-400'
                      : activeRun.status === 'INTERRUPTED'
                      ? 'text-amber-400'
                      : 'text-slate-300'
                  }`}
                >
                  {activeRun.status} ({computeDirectorCompletionPercent(activeRun.stages_completed)}%)
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-1">{activeRun.request_text}</p>
            </div>

            <div className="flex items-center gap-2">
              {activeRun.status === 'INTERRUPTED' && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleResumeRun(activeRun.run_id)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                >
                  <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                  Resume Run From Checkpoint
                </button>
              )}
              {directorRuns.length > 1 && (
                <select
                  aria-label="Select Director Run"
                  value={activeRun.run_id}
                  onChange={(e) => setActiveRunId(e.target.value)}
                  className="px-2.5 py-1.5 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-200"
                >
                  {directorRuns.map((r) => (
                    <option key={r.run_id} value={r.run_id}>
                      {r.run_id} [{r.status}]
                    </option>
                  ))}
                </select>
              )}
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
            {DIRECTOR_STAGE_LIST.map((stageName, idx) => {
              const done = activeRun.stages_completed.includes(stageName);
              return (
                <div
                  key={stageName}
                  className={`px-2.5 py-2 border text-[11px] font-mono ${
                    done
                      ? 'bg-emerald-950/30 border-emerald-700/70 text-emerald-300'
                      : 'bg-slate-950 border-slate-800 text-slate-500'
                  }`}
                >
                  <div className="tabular-nums text-[10px] opacity-75">STAGE {idx + 1}</div>
                  <div className="truncate font-semibold">{stageName.replace(/_/g, ' ')}</div>
                </div>
              );
            })}
          </div>

          {Object.keys(activeRun.artifacts ?? {}).length > 0 && (
            <div className="pt-2 border-t border-slate-800">
              <div className="text-xs font-medium text-slate-300 mb-2">
                Generated Production Deliverables (All staged locally — human approval required prior to external publish)
              </div>
              <div className="flex flex-wrap gap-2">
                {Object.entries(activeRun.artifacts).map(([key, relPath]) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => void handleOpenArtifact(relPath)}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-mono bg-slate-950 border border-slate-700 hover:border-amber-400 text-slate-200"
                  >
                    <Eye className="w-3 h-3 text-amber-400" aria-hidden="true" />
                    <span>{key}:</span>
                    <span className="text-amber-300">{relPath.split('/').pop()}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {previewArtifact && (
            <div className="border border-slate-800 bg-slate-950 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-mono text-amber-400">{previewArtifact.path}</span>
                <a
                  href={`/api/artifact?path=${encodeURIComponent(previewArtifact.path)}&download=1`}
                  className="inline-flex items-center gap-1.5 px-3 py-1 text-xs font-medium bg-slate-800 border border-slate-700 text-slate-100 hover:border-amber-400"
                >
                  <Download className="w-3.5 h-3.5" aria-hidden="true" />
                  Download
                </a>
              </div>
              {previewArtifact.ext === '.mp4' && (
                <video
                  controls
                  src={`/api/artifact?path=${encodeURIComponent(previewArtifact.path)}`}
                  className="w-full max-w-2xl border border-slate-800 bg-black"
                />
              )}
              {previewArtifact.ext === '.wav' && (
                <audio
                  controls
                  src={`/api/artifact?path=${encodeURIComponent(previewArtifact.path)}`}
                  className="w-full max-w-xl"
                />
              )}
              {previewArtifact.ext === '.svg' && (
                <img
                  referrerPolicy="no-referrer"
                  src={`/api/artifact?path=${encodeURIComponent(previewArtifact.path)}`}
                  alt="Generated studio output"
                  className="w-full max-w-2xl border border-slate-800"
                />
              )}
              {previewArtifact.textContent !== null && (
                <pre className="max-h-72 overflow-auto p-3 border border-slate-800 bg-slate-900 text-xs font-mono text-slate-200 whitespace-pre-wrap">
                  {previewArtifact.textContent.slice(0, 12000)}
                </pre>
              )}
            </div>
          )}
        </div>
      )}

      {/* Professional Project Lifecycle Manager */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-slate-100">Project Lifecycle &amp; Backup Manager</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Search, tag, duplicate, snapshot versions, archive, inspect storage usage, and export JSON backup bundles.
            </p>
          </div>
          {lifecycleNote && <span className="text-xs font-mono text-emerald-400">{lifecycleNote}</span>}
        </div>

        <form onSubmit={(e) => void handleCreateSubmit(e)} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-3">
            <label htmlFor="cc-project-title" className="block text-xs text-slate-400 mb-1">
              New Project Title
            </label>
            <input
              id="cc-project-title"
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Solar System Course"
              className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-7">
            <label htmlFor="cc-project-obj" className="block text-xs text-slate-400 mb-1">
              Objective
            </label>
            <input
              id="cc-project-obj"
              type="text"
              value={newObjective}
              onChange={(e) => setNewObjective(e.target.value)}
              placeholder="Interactive STEM presentation with Young Master"
              className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-600 text-slate-100 hover:border-amber-400 disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              Create Plan
            </button>
          </div>
        </form>

        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-800">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-2.5" aria-hidden="true" />
            <input
              type="text"
              aria-label="Search projects"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search by title, objective, or ID..."
              className="w-full pl-8 pr-3 py-1.5 text-xs bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <input
            type="text"
            aria-label="Filter by tag"
            value={tagFilter}
            onChange={(e) => setTagFilter(e.target.value)}
            placeholder="Filter tag..."
            className="w-40 px-3 py-1.5 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
          />
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={showArchived}
              onChange={(e) => setShowArchived(e.target.checked)}
              className="accent-amber-500"
            />
            Show Archived
          </label>
        </div>

        <div className="overflow-x-auto border border-slate-800">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/60">
                <th className="py-2.5 px-3 font-medium">Project</th>
                <th className="py-2.5 px-3 font-medium">Status</th>
                <th className="py-2.5 px-3 font-medium">Tags</th>
                <th className="py-2.5 px-3 font-medium text-right">Storage / Ver</th>
                <th className="py-2.5 px-3 font-medium text-right">Lifecycle Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/80">
              {filteredProjects.map((p) => (
                <tr key={p.project_id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 px-3">
                    <div className="font-mono text-amber-400 font-semibold">{p.project_id}</div>
                    <div className="text-slate-100 font-medium">{p.title}</div>
                  </td>
                  <td className="py-2.5 px-3 font-mono whitespace-nowrap">
                    <span className={p.status === 'COMPLETED' ? 'text-emerald-400' : 'text-slate-300'}>
                      {p.status}
                    </span>
                    {p.archived && <div className="text-[10px] text-slate-500">ARCHIVED</div>}
                  </td>
                  <td className="py-2.5 px-3">
                    <div className="flex flex-wrap items-center gap-1 mb-1">
                      {(p.tags ?? []).map((t) => (
                        <span key={t} className="px-1.5 py-0.5 text-[10px] font-mono border border-slate-700 bg-slate-950 text-slate-300">
                          {t}
                        </span>
                      ))}
                    </div>
                    <div className="flex items-center gap-1">
                      <input
                        type="text"
                        aria-label={`Add tag to ${p.project_id}`}
                        value={tagInputs[p.project_id] ?? ''}
                        onChange={(e) => setTagInputs((prev) => ({...prev, [p.project_id]: e.target.value}))}
                        placeholder="+tag"
                        className="w-20 px-1.5 py-0.5 text-[11px] font-mono bg-slate-950 border border-slate-800 text-slate-200"
                      />
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleAddTag(p.project_id)}
                        title="Add Tag"
                        className="p-1 border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
                      >
                        <Tag className="w-3 h-3" aria-hidden="true" />
                      </button>
                    </div>
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono tabular-nums text-slate-300 whitespace-nowrap">
                    <div>{formatStorageBytes(p.storage_bytes ?? 0)}</div>
                    <div className="text-[10px] text-slate-500">v{p.versions_count ?? 0}</div>
                  </td>
                  <td className="py-2.5 px-3 text-right whitespace-nowrap">
                    <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleInspect(p.project_id)}
                        className="inline-flex items-center gap-1 px-2 py-1 border border-slate-700 bg-slate-950 text-slate-200 hover:border-amber-400"
                      >
                        <FolderOpen className="w-3 h-3" aria-hidden="true" />
                        Inspect
                      </button>
                      <button
                        type="button"
                        disabled={busy || p.status === 'COMPLETED'}
                        onClick={() => void onRunProject(p.project_id)}
                        className="inline-flex items-center gap-1 px-2 py-1 bg-amber-500 text-slate-950 font-semibold hover:bg-amber-400 disabled:opacity-40"
                      >
                        {p.status === 'COMPLETED' ? <CheckCircle2 className="w-3 h-3" /> : <Play className="w-3 h-3" />}
                        {p.status === 'COMPLETED' ? 'Done' : 'Run'}
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onExecuteCli(`zero project duplicate ${p.project_id}`)}
                        title="Duplicate Project"
                        className="p-1 border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
                      >
                        <Copy className="w-3 h-3" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onExecuteCli(`zero project version ${p.project_id}`)}
                        title="Save Version Snapshot"
                        className="p-1 border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
                      >
                        <Save className="w-3 h-3" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void handleBackupProject(p.project_id)}
                        title="Export Backup Bundle"
                        className="p-1 border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
                      >
                        <Film className="w-3 h-3" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void onExecuteCli(`zero project ${p.archived ? 'unarchive' : 'archive'} ${p.project_id}`)
                        }
                        title={p.archived ? 'Unarchive Project' : 'Archive Project'}
                        className="p-1 border border-slate-700 bg-slate-950 text-slate-300 hover:border-amber-400"
                      >
                        <Archive className="w-3 h-3" aria-hidden="true" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {filteredProjects.length === 0 && (
                <tr>
                  <td colSpan={5} className="py-6 text-center text-slate-500">
                    No matching projects. Launch a Director Run above or create a new project plan.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {selectedDetail && (
          <div className="border border-slate-800 bg-slate-950 p-4 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-mono text-amber-400">
                {selectedDetail.project.project_id} — {selectedDetail.tasks.length} tasks
              </span>
              <button
                type="button"
                onClick={() => setSelectedDetail(null)}
                className="text-xs font-mono text-slate-400 hover:text-slate-200"
              >
                Close
              </button>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-2 text-xs font-mono">
              {selectedDetail.tasks.map((t) => (
                <div key={t.task_id} className="border border-slate-800 bg-slate-900/60 px-3 py-2 flex items-center justify-between gap-2">
                  <span className="truncate text-slate-200">
                    <span className="text-amber-400">{t.assigned_agent}</span> · {t.description}
                  </span>
                  <span className={t.status === 'COMPLETED' ? 'text-emerald-400 shrink-0' : 'text-slate-400 shrink-0'}>
                    {t.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
