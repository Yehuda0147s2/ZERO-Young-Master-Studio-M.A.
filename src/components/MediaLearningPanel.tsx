import React, {useState} from 'react';
import {BookOpen, Download, Film, Music, Play, ShieldAlert} from 'lucide-react';
import type {
  CliRunEntry,
  CourseRecord,
  MusicAnalysisResult,
  ProjectRecord,
  ShortVariationRecord,
} from '../types';

interface MediaLearningPanelProps {
  projects: ProjectRecord[];
  courses: CourseRecord[];
  busy: boolean;
  onExecuteCli: (command: string) => Promise<CliRunEntry | null>;
}

export function MediaLearningPanel({projects, courses, busy, onExecuteCli}: MediaLearningPanelProps) {
  // Music & Audio Intelligence state
  const [musicTopic, setMusicTopic] = useState('AI Learning Documentary');
  const [musicMood, setMusicMood] = useState('educational_inspiring');
  const [musicResult, setMusicResult] = useState<{
    midi_path: string;
    master_wav_path: string;
    stems: string[];
    bpm: number;
    note_count: number;
    analysis: MusicAnalysisResult;
  } | null>(null);

  // Shorts Autopilot 2.0 state
  const [shortsProjectId, setShortsProjectId] = useState(projects[0]?.project_id ?? '');
  const [shortsAspect, setShortsAspect] = useState<'9:16' | '1:1'>('9:16');
  const [shortsPack, setShortsPack] = useState<ShortVariationRecord[]>([]);
  const [activeShortVideo, setActiveShortVideo] = useState<string | null>(null);

  // Course Engine state
  const [courseTopic, setCourseTopic] = useState('Machine Learning Fundamentals');
  const [courseDifficulty, setCourseDifficulty] = useState<'beginner' | 'intermediate' | 'advanced'>('intermediate');
  const [courseLang, setCourseLang] = useState<'en' | 'he'>('en');
  const [selectedCourseId, setSelectedCourseId] = useState<string | null>(null);
  const [quizSelection, setQuizSelection] = useState<Record<string, number>>({});

  const activeCourse = courses.find((c) => c.course_id === selectedCourseId) ?? courses[0] ?? null;

  const handleComposeMusic = async (e: React.FormEvent) => {
    e.preventDefault();
    const safe = musicTopic.trim().replace(/"/g, "'") || 'Studio Theme';
    const entry = await onExecuteCli(
      `zero --json music compose "${safe}" --mood ${musicMood} --duration 12`
    );
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as {
          midi_path: string;
          master_wav_path: string;
          stems: string[];
          bpm: number;
          note_count: number;
          analysis: MusicAnalysisResult;
        };
        setMusicResult(parsed);
      } catch {
        // handled cleanly
      }
    }
  };

  const handleGenerateShorts = async (e: React.FormEvent) => {
    e.preventDefault();
    const pid = shortsProjectId || projects[0]?.project_id;
    if (!pid) return;
    const entry = await onExecuteCli(
      `zero --json shorts generate ${pid} --aspect ${shortsAspect} --count 4`
    );
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as {variations?: ShortVariationRecord[]};
        if (parsed.variations) {
          setShortsPack(parsed.variations);
          const firstVid = parsed.variations.find((v) => v.video_path)?.video_path ?? null;
          setActiveShortVideo(firstVid);
        }
      } catch {
        // handled
      }
    }
  };

  const handleGenerateCourse = async (e: React.FormEvent) => {
    e.preventDefault();
    const safe = courseTopic.trim().replace(/"/g, "'") || 'Artificial Intelligence';
    const entry = await onExecuteCli(
      `zero --json learn course "${safe}" --difficulty ${courseDifficulty} --lang ${courseLang}`
    );
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as {course_id?: string};
        if (parsed.course_id) setSelectedCourseId(parsed.course_id);
      } catch {
        // snapshot refresh brings new course
      }
    }
  };

  return (
    <section className="space-y-6" aria-label="Music Studio, Shorts Autopilot, and Course Engine">
      {/* 1. Music & Audio Intelligence */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <Music className="w-4 h-4 text-amber-400" aria-hidden="true" />
              Music &amp; Audio Intelligence Studio
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Composes Standard MIDI (.mid SMF Type-1), reversible audio stems (melody, bass, SFX), mastered WAV, and real PCM loudness/clipping telemetry.
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleComposeMusic(e)} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-6">
            <label htmlFor="music-topic-input" className="block text-xs text-slate-400 mb-1">
              Composition Seed / Theme
            </label>
            <input
              id="music-topic-input"
              type="text"
              value={musicTopic}
              onChange={(e) => setMusicTopic(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-3">
            <label htmlFor="music-mood-select" className="block text-xs text-slate-400 mb-1">
              Mood Progression
            </label>
            <select
              id="music-mood-select"
              value={musicMood}
              onChange={(e) => setMusicMood(e.target.value)}
              className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200"
            >
              <option value="educational_inspiring">Educational Inspiring (104 BPM)</option>
              <option value="tech_focus">Tech Focus (116 BPM)</option>
              <option value="documentary_calm">Documentary Calm (86 BPM)</option>
              <option value="shorts_energetic">Shorts Energetic (124 BPM)</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              Compose MIDI + WAV Stems
            </button>
          </div>
        </form>

        {musicResult && (
          <div className="border border-slate-800 bg-slate-950 p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs font-mono text-slate-200 tabular-nums">
                BPM: {musicResult.bpm} · Notes: {musicResult.note_count} · Peak: {musicResult.analysis.peak_dbfs} dBFS · RMS:{' '}
                {musicResult.analysis.rms_dbfs} dBFS · Clipping:{' '}
                <span className={musicResult.analysis.clipping_detected ? 'text-red-400' : 'text-emerald-400'}>
                  {musicResult.analysis.clipping_detected ? 'DETECTED' : 'CLEAN (0 samples)'}
                </span>
              </div>
              <a
                href={`/api/artifact?path=${encodeURIComponent(musicResult.midi_path)}&download=1`}
                className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-mono border border-slate-700 bg-slate-900 text-amber-300 hover:border-amber-400"
              >
                <Download className="w-3 h-3" aria-hidden="true" />
                Download .MID
              </a>
            </div>
            <audio
              controls
              src={`/api/artifact?path=${encodeURIComponent(musicResult.master_wav_path)}`}
              className="w-full max-w-xl"
            />
            <div className="flex flex-wrap gap-2 text-xs font-mono">
              {musicResult.stems.map((s) => (
                <a
                  key={s}
                  href={`/api/artifact?path=${encodeURIComponent(s)}&download=1`}
                  className="px-2 py-1 border border-slate-800 bg-slate-900 text-slate-300 hover:border-amber-400"
                >
                  {s.split('/').pop()}
                </a>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* 2. Shorts Autopilot 2.0 */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <Film className="w-4 h-4 text-amber-400" aria-hidden="true" />
              Shorts Autopilot 2.0 (9:16 &amp; 1:1 Multi-Platform)
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Renders FFmpeg MP4 clips with safe-area metadata, thumbnails, hashtags, and strict human review gate (PENDING_REVIEW).
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleGenerateShorts(e)} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-6">
            <label htmlFor="shorts-project-select" className="block text-xs text-slate-400 mb-1">
              Source Project
            </label>
            <select
              id="shorts-project-select"
              value={shortsProjectId || projects[0]?.project_id || ''}
              onChange={(e) => setShortsProjectId(e.target.value)}
              className="w-full px-2.5 py-2 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-200"
            >
              {projects.map((p) => (
                <option key={p.project_id} value={p.project_id}>
                  {p.project_id} — {p.title.slice(0, 48)}
                </option>
              ))}
              {projects.length === 0 && <option value="">Create a project first</option>}
            </select>
          </div>
          <div className="md:col-span-3">
            <label htmlFor="shorts-aspect-select" className="block text-xs text-slate-400 mb-1">
              Target Aspect Ratio
            </label>
            <select
              id="shorts-aspect-select"
              value={shortsAspect}
              onChange={(e) => setShortsAspect(e.target.value as '9:16' | '1:1')}
              className="w-full px-2.5 py-2 text-xs font-mono bg-slate-950 border border-slate-700 text-slate-200"
            >
              <option value="9:16">9:16 Vertical (720x1280)</option>
              <option value="1:1">1:1 Square Feed (720x720)</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <button
              type="submit"
              disabled={busy || projects.length === 0}
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
            >
              Generate 4 Platform Shorts
            </button>
          </div>
        </form>

        {shortsPack.length > 0 && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {shortsPack.map((v) => (
                <div key={v.short_id} className="border border-slate-800 bg-slate-950 p-4 space-y-2 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-amber-400">{v.platform}</span>
                    <span className="font-mono text-slate-400 tabular-nums">
                      {v.aspect_ratio} ({v.resolution}) · {v.approval_status}
                    </span>
                  </div>
                  <div className="text-slate-100 font-medium">{v.hook}</div>
                  <div className="text-slate-400">{v.shortened_script}</div>
                  <div className="font-mono text-[11px] text-slate-500">
                    Safe-area: top={v.caption_safe_area.top_px}px / bottom={v.caption_safe_area.bottom_px}px ·{' '}
                    {v.hashtags.join(' ')}
                  </div>
                  {v.video_path && (
                    <div className="flex items-center gap-3 pt-1">
                      <button
                        type="button"
                        onClick={() => setActiveShortVideo(v.video_path)}
                        className="px-2.5 py-1 border border-slate-700 bg-slate-900 text-slate-200 hover:border-amber-400"
                      >
                        Preview MP4
                      </button>
                      <a
                        href={`/api/artifact?path=${encodeURIComponent(v.video_path)}&download=1`}
                        className="text-emerald-400 underline font-mono"
                      >
                        Download MP4
                      </a>
                    </div>
                  )}
                </div>
              ))}
            </div>

            {activeShortVideo && (
              <div className="border border-slate-800 bg-slate-950 p-4">
                <div className="text-xs font-mono text-amber-400 mb-2">{activeShortVideo}</div>
                <video
                  controls
                  src={`/api/artifact?path=${encodeURIComponent(activeShortVideo)}`}
                  className="max-h-96 border border-slate-800 bg-black"
                />
              </div>
            )}
          </div>
        )}
      </div>

      {/* 3. Educational Intelligence & Course Engine */}
      <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-slate-100 flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-amber-400" aria-hidden="true" />
              Educational Intelligence &amp; Curriculum Engine
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Builds courses with objectives, SVG diagrams, adaptive remediation notes, interactive quizzes, and separated verified factual claims.
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleGenerateCourse(e)} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-5">
            <label htmlFor="course-topic-input" className="block text-xs text-slate-400 mb-1">
              Course Subject
            </label>
            <input
              id="course-topic-input"
              type="text"
              value={courseTopic}
              onChange={(e) => setCourseTopic(e.target.value)}
              className="w-full px-3 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-100 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <label htmlFor="course-diff-select" className="block text-xs text-slate-400 mb-1">
              Difficulty
            </label>
            <select
              id="course-diff-select"
              value={courseDifficulty}
              onChange={(e) => setCourseDifficulty(e.target.value as 'beginner' | 'intermediate' | 'advanced')}
              className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200"
            >
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
          </div>
          <div className="md:col-span-2">
            <label htmlFor="course-lang-select" className="block text-xs text-slate-400 mb-1">
              Language
            </label>
            <select
              id="course-lang-select"
              value={courseLang}
              onChange={(e) => setCourseLang(e.target.value as 'en' | 'he')}
              className="w-full px-2.5 py-2 text-xs bg-slate-950 border border-slate-700 text-slate-200"
            >
              <option value="en">English</option>
              <option value="he">Hebrew (RTL)</option>
            </select>
          </div>
          <div className="md:col-span-3">
            <button
              type="submit"
              disabled={busy}
              className="w-full px-4 py-2 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
            >
              Generate Course Pack
            </button>
          </div>
        </form>

        {courses.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800">
            {courses.map((c) => (
              <button
                key={c.course_id}
                type="button"
                onClick={() => setSelectedCourseId(c.course_id)}
                className={`px-2.5 py-1 text-xs font-mono border ${
                  activeCourse?.course_id === c.course_id
                    ? 'border-amber-400 bg-slate-800 text-amber-300'
                    : 'border-slate-800 bg-slate-950 text-slate-400 hover:text-slate-100'
                }`}
              >
                {c.course_id} · {c.course_title.slice(0, 32)}
              </button>
            ))}
          </div>
        )}

        {activeCourse && (
          <div className="border border-slate-800 bg-slate-950 p-4 space-y-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-slate-800 pb-2">
              <h3 className="text-sm font-semibold text-slate-100">{activeCourse.course_title}</h3>
              <span className="text-xs font-mono text-slate-400">
                {activeCourse.difficulty} · {activeCourse.target_audience}
              </span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
              <div className="border border-slate-800 bg-slate-900/50 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-emerald-400 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5" aria-hidden="true" />
                  VERIFIED FACTUAL CLAIMS (Cited)
                </div>
                {activeCourse.verified_claims.map((clm) => (
                  <div key={clm.claim_id} className="text-slate-200">
                    <span className="font-mono text-emerald-400">[{clm.claim_id}]</span> {clm.statement}{' '}
                    <span className="text-slate-500">({clm.citation})</span>
                  </div>
                ))}
              </div>

              <div className="border border-slate-800 bg-slate-900/50 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-amber-400">ADAPTIVE REMEDIATION NOTES</div>
                {activeCourse.adaptive_notes.map((adp) => (
                  <div key={adp.concept} className="text-slate-300">
                    <div>
                      Concept: <span className="text-slate-100 font-semibold">{adp.concept}</span> ({adp.complexity_flag})
                    </div>
                    <div className="text-slate-400 mt-1">{adp.simplified_explanation}</div>
                  </div>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {activeCourse.modules.map((mod) => {
                const lsn = mod.lessons[0];
                if (!lsn) return null;
                const q = lsn.quiz[0];
                const picked = quizSelection[lsn.lesson_id];
                return (
                  <div key={lsn.lesson_id} className="border border-slate-800 bg-slate-900/40 p-3 space-y-3 text-xs">
                    <div className="font-semibold text-slate-100">
                      Module {mod.module_index}: {mod.title}
                    </div>
                    <p className="text-slate-300">{lsn.pedagogical_explanation}</p>
                    <img
                      referrerPolicy="no-referrer"
                      src={`/api/artifact?path=${encodeURIComponent(lsn.diagram_svg)}`}
                      alt={`Diagram for ${mod.title}`}
                      className="w-full border border-slate-800"
                    />
                    {q && (
                      <div className="space-y-1.5 pt-2 border-t border-slate-800">
                        <div className="font-medium text-slate-200">{q.question}</div>
                        {q.options.map((opt, idx) => (
                          <button
                            key={opt}
                            type="button"
                            onClick={() => setQuizSelection((prev) => ({...prev, [lsn.lesson_id]: idx}))}
                            className={`w-full text-left px-2.5 py-1.5 border ${
                              picked === idx
                                ? idx === q.answer_index
                                  ? 'border-emerald-500 bg-emerald-950/40 text-emerald-300'
                                  : 'border-red-500 bg-red-950/40 text-red-300'
                                : 'border-slate-800 bg-slate-950 text-slate-300 hover:border-slate-600'
                            }`}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
