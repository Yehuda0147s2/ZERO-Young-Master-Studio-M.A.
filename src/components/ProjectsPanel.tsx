import React, {useState} from 'react';
import {CheckCircle2, Download, Eye, Film, FolderOpen, Play, Plus} from 'lucide-react';
import type {ProjectRecord, TaskRecord} from '../types';

interface ProjectsPanelProps {
  projects: ProjectRecord[];
  busy: boolean;
  onCreateProject: (title: string, objective: string) => Promise<void>;
  onRunFactoryVideo: (topic: string) => Promise<string | null>;
  onRunProject: (projectId: string) => Promise<void>;
  onInspectProject: (projectId: string) => Promise<{project: ProjectRecord; tasks: TaskRecord[]} | null>;
  onFetchArtifactText?: (relPath: string) => Promise<string>;
}

function artifactExtension(relPath: string): string {
  const idx = relPath.lastIndexOf('.');
  return idx >= 0 ? relPath.slice(idx).toLowerCase() : '';
}

export function ProjectsPanel({
  projects,
  busy,
  onCreateProject,
  onRunFactoryVideo,
  onRunProject,
  onInspectProject,
  onFetchArtifactText,
}: ProjectsPanelProps) {
  const [title, setTitle] = useState('');
  const [objective, setObjective] = useState('');
  const [formError, setFormError] = useState<string | null>(null);
  const [selectedDetail, setSelectedDetail] = useState<{
    project: ProjectRecord;
    tasks: TaskRecord[];
  } | null>(null);
  const [previewArtifact, setPreviewArtifact] = useState<{
    path: string;
    ext: string;
    textContent: string | null;
  } | null>(null);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) {
      setFormError('Project title is required.');
      return;
    }
    setFormError(null);
    await onCreateProject(title.trim(), objective.trim() || title.trim());
    setTitle('');
    setObjective('');
  };

  const handleRunVideoFactory = async () => {
    const topic = objective.trim() || title.trim();
    if (!topic) {
      setFormError('Enter a title or production topic to launch Video Factory.');
      return;
    }
    setFormError(null);
    const createdPid = await onRunFactoryVideo(topic);
    setTitle('');
    setObjective('');
    if (createdPid) {
      await handleInspect(createdPid);
    }
  };

  const handleInspect = async (pid: string) => {
    const detail = await onInspectProject(pid);
    if (detail) {
      setSelectedDetail(detail);
      setPreviewArtifact(null);
    }
  };

  const handleRunAndInspect = async (pid: string) => {
    await onRunProject(pid);
    const detail = await onInspectProject(pid);
    if (detail) {
      setSelectedDetail(detail);
      setPreviewArtifact(null);
    }
  };

  const handlePreviewArtifact = async (relPath: string) => {
    const ext = artifactExtension(relPath);
    if (ext === '.mp4' || ext === '.wav' || ext === '.svg') {
      setPreviewArtifact({path: relPath, ext, textContent: null});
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

  return (
    <section className="space-y-6" aria-label="Production Projects and Media Factory">
      <div className="border border-slate-800 bg-slate-900/80 p-5">
        <h2 className="text-base font-semibold text-slate-100">
          Production Factory &amp; Project Orchestrator
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          ZERO decomposes each topic across 9 stages: Research, Visual Identity, glTF 2.0 3D Stage, Animation, WAV/SRT Narration, FFmpeg 1280x720 MP4, QA, and Local Distribution.
        </p>

        <form onSubmit={handleCreate} className="mt-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-3">
            <label htmlFor="project-title" className="block text-xs font-medium text-slate-300 mb-1.5">
              Project Title
            </label>
            <input
              id="project-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="AI Education"
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-5">
            <label htmlFor="project-objective" className="block text-xs font-medium text-slate-300 mb-1.5">
              Production Objective / Topic
            </label>
            <input
              id="project-objective"
              type="text"
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="Create a Hebrew educational video about artificial intelligence"
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold bg-slate-800 border border-slate-600 text-slate-100 hover:border-amber-400 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              Create Plan
            </button>
          </div>
          <div className="md:col-span-2">
            <button
              type="button"
              disabled={busy}
              onClick={() => void handleRunVideoFactory()}
              className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              <Film className="w-3.5 h-3.5" aria-hidden="true" />
              Run Video Factory
            </button>
          </div>
        </form>
        {formError && (
          <p role="alert" className="mt-2 text-xs text-red-400">
            {formError}
          </p>
        )}
      </div>

      <div className="border border-slate-800 bg-slate-900/80">
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-800">
          <h3 className="text-sm font-semibold text-slate-100">Registered Projects</h3>
          <span className="text-xs font-mono text-slate-400 tabular-nums">
            {projects.length} total
          </span>
        </div>

        {projects.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No projects created yet. Click <span className="text-amber-400 font-semibold">Run Video Factory</span> above or run{' '}
            <code className="font-mono text-amber-400">zero factory video &quot;AI Education&quot;</code>.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400 bg-slate-950/40">
                  <th className="py-3 px-4 font-medium">Project ID</th>
                  <th className="py-3 px-4 font-medium">Title &amp; Objective</th>
                  <th className="py-3 px-4 font-medium">Status</th>
                  <th className="py-3 px-4 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {projects.map((p) => (
                  <tr key={p.project_id} className="hover:bg-slate-800/40 transition-colors">
                    <td className="py-3 px-4 font-mono text-xs text-amber-400 whitespace-nowrap">
                      {p.project_id}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-100">{p.title}</div>
                      <div className="text-xs text-slate-400 truncate max-w-xl">{p.objective}</div>
                    </td>
                    <td className="py-3 px-4 font-mono text-xs whitespace-nowrap">
                      <span
                        className={
                          p.status === 'COMPLETED'
                            ? 'text-emerald-400'
                            : p.status === 'FAILED'
                            ? 'text-red-400'
                            : 'text-slate-200'
                        }
                      >
                        {p.status}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-2">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleInspect(p.project_id)}
                          aria-label={`Inspect ${p.project_id}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-slate-200 bg-slate-800 border border-slate-700 hover:border-slate-500 transition-colors"
                        >
                          <FolderOpen className="w-3.5 h-3.5" aria-hidden="true" />
                          Inspect
                        </button>
                        <button
                          type="button"
                          disabled={busy || p.status === 'COMPLETED'}
                          onClick={() => void handleRunAndInspect(p.project_id)}
                          aria-label={`Run Pipeline ${p.project_id}`}
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold text-slate-950 bg-amber-500 hover:bg-amber-400 disabled:opacity-40 transition-colors"
                        >
                          {p.status === 'COMPLETED' ? (
                            <>
                              <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                              Verified
                            </>
                          ) : (
                            <>
                              <Play className="w-3.5 h-3.5" aria-hidden="true" />
                              Run Pipeline
                            </>
                          )}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedDetail && (
        <div className="border border-slate-800 bg-slate-900/80">
          <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 border-b border-slate-800">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Task DAG &amp; Verified Artifacts — {selectedDetail.project.project_id}
              </h3>
              <p className="text-xs text-slate-400 font-mono mt-0.5">
                {selectedDetail.project.workspace_path}/outputs
              </p>
            </div>
            <span className="text-xs font-mono text-slate-300 tabular-nums">
              {selectedDetail.tasks.length} tasks
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                  <th className="py-2.5 px-4 font-medium">Task ID</th>
                  <th className="py-2.5 px-4 font-medium">Agent</th>
                  <th className="py-2.5 px-4 font-medium">Status</th>
                  <th className="py-2.5 px-4 font-medium">Verified Output Files (Click to Preview)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80 font-mono">
                {selectedDetail.tasks.map((t) => (
                  <tr key={t.task_id}>
                    <td className="py-2.5 px-4 text-slate-300 whitespace-nowrap">{t.task_id}</td>
                    <td className="py-2.5 px-4 text-amber-400 whitespace-nowrap">{t.assigned_agent}</td>
                    <td className="py-2.5 px-4 whitespace-nowrap">
                      <span className={t.status === 'COMPLETED' ? 'text-emerald-400' : 'text-slate-300'}>
                        {t.status}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-slate-300">
                      {t.output_files.length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {t.output_files.map((filePath) => (
                            <button
                              key={filePath}
                              type="button"
                              onClick={() => void handlePreviewArtifact(filePath)}
                              className="inline-flex items-center gap-1 px-2 py-0.5 bg-slate-950 border border-slate-700 hover:border-amber-400 text-slate-200 transition-colors"
                            >
                              <Eye className="w-3 h-3 text-amber-400" aria-hidden="true" />
                              {filePath.split('/').pop()}
                            </button>
                          ))}
                        </div>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {previewArtifact && (
            <div className="border-t border-slate-800 bg-slate-950 p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="text-xs font-mono text-amber-400">{previewArtifact.path}</div>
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
                  src={`/api/artifact?path=${encodeURIComponent(previewArtifact.path)}`}
                  alt="Generated studio storyboard cover"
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
    </section>
  );
}
