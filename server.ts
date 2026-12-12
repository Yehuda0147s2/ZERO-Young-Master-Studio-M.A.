import {execFile} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {promisify} from 'node:util';
import express from 'express';
import {parseSafeZeroCommand} from './src/lib/cliParser.ts';

const execFileAsync = promisify(execFile);

const ROOT_DIR = path.resolve(process.cwd());
const STUDIO_DIR = path.join(ROOT_DIR, 'ZERO_YOUNG_MASTER_STUDIO');
const CLI_ENTRYPOINT = path.join(STUDIO_DIR, 'cli', 'main.py');

interface CliExecResult {
  ok: boolean;
  exitCode: number;
  stdout: string;
  stderr: string;
  durationMs: number;
  command: string;
}

async function runZeroArgs(args: string[], displayCommand: string): Promise<CliExecResult> {
  const started = Date.now();
  try {
    const {stdout, stderr} = await execFileAsync('python3', [CLI_ENTRYPOINT, ...args], {
      cwd: STUDIO_DIR,
      timeout: 90000,
      maxBuffer: 4 * 1024 * 1024,
      env: {
        ...process.env,
        ZERO_HOME: STUDIO_DIR,
      },
    });
    return {
      ok: true,
      exitCode: 0,
      stdout,
      stderr,
      durationMs: Date.now() - started,
      command: displayCommand,
    };
  } catch (err: unknown) {
    const e = err as {code?: number; stdout?: string; stderr?: string; message?: string};
    return {
      ok: false,
      exitCode: typeof e.code === 'number' ? e.code : 1,
      stdout: e.stdout ?? '',
      stderr: e.stderr ?? e.message ?? 'CLI execution failed.',
      durationMs: Date.now() - started,
      command: displayCommand,
    };
  }
}

async function runZeroJson<T>(args: string[]): Promise<T> {
  const res = await runZeroArgs(['--json', ...args], `zero --json ${args.join(' ')}`);
  if (!res.ok && !res.stdout.trim()) {
    throw new Error(res.stderr || `Command failed: ${res.command}`);
  }
  return JSON.parse(res.stdout) as T;
}

const ARTIFACT_MIME_BY_EXT: Record<string, string> = {
  '.mp4': 'video/mp4',
  '.wav': 'audio/wav',
  '.mid': 'audio/midi',
  '.svg': 'image/svg+xml',
  '.gltf': 'model/gltf+json',
  '.html': 'text/html; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.md': 'text/markdown; charset=utf-8',
  '.srt': 'text/plain; charset=utf-8',
  '.txt': 'text/plain; charset=utf-8',
};

function resolveConfinedArtifactPath(relPath: string): string | null {
  if (!relPath || relPath.includes('\0') || relPath.includes('..') || path.isAbsolute(relPath)) {
    return null;
  }
  const normalized = relPath.replace(/\\/g, '/').replace(/^\/+/, '');
  const isAllowedPrefix =
    /^projects\/[A-Za-z0-9][A-Za-z0-9_.-]{0,63}\/outputs\/.+/.test(normalized) ||
    /^output\/[A-Za-z0-9][A-Za-z0-9_.-]{0,63}(\/.*)?$/.test(normalized);
  if (!isAllowedPrefix) {
    return null;
  }
  const projectsBase = path.resolve(STUDIO_DIR, 'projects');
  const outputBase = path.resolve(STUDIO_DIR, 'output');
  const candidate = path.resolve(STUDIO_DIR, normalized);
  if (candidate.startsWith(projectsBase + path.sep) || candidate.startsWith(outputBase + path.sep)) {
    return candidate;
  }
  return null;
}

async function startServer(): Promise<void> {
  const app = express();
  app.use(express.json({limit: '128kb'}));

  app.get('/api/health', (_req, res) => {
    res.json({ok: true, studioDirExists: fs.existsSync(CLI_ENTRYPOINT)});
  });

  app.post('/api/cli', async (req, res) => {
    const rawCommand = typeof req.body?.command === 'string' ? req.body.command : '';
    const parsed = parseSafeZeroCommand(rawCommand);
    if (!parsed.ok) {
      res.status(400).json({
        ok: false,
        exitCode: 2,
        stdout: '',
        stderr: parsed.error,
        durationMs: 0,
        command: rawCommand,
      });
      return;
    }
    const result = await runZeroArgs(parsed.args, parsed.displayCommand);
    res.json(result);
  });

  app.get('/api/world', async (_req, res) => {
    try {
      const worldStatus = await runZeroJson<Record<string, unknown>>(['world', 'status']);
      res.json(worldStatus);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to load studio world';
      res.status(500).json({error: message});
    }
  });

  app.get('/api/artifact', (req, res) => {
    const relPath = typeof req.query.path === 'string' ? req.query.path : '';
    const resolved = resolveConfinedArtifactPath(relPath);
    if (!resolved) {
      res.status(403).json({error: 'Artifact path must remain inside project outputs/ or output/.'});
      return;
    }
    if (!fs.existsSync(resolved) || !fs.statSync(resolved).isFile()) {
      res.status(404).json({error: 'Artifact file not found.'});
      return;
    }
    const ext = path.extname(resolved).toLowerCase();
    const mime = ARTIFACT_MIME_BY_EXT[ext] ?? 'application/octet-stream';
    res.type(mime);
    if (req.query.download === '1') {
      res.download(resolved, path.basename(resolved));
      return;
    }
    res.sendFile(resolved);
  });

  app.get('/api/snapshot', async (_req, res) => {
    try {
      // Ensure DB is initialized on first snapshot if missing
      const statusCheck = await runZeroJson<{initialized: boolean}>(['status']);
      if (!statusCheck.initialized) {
        await runZeroArgs(['init'], 'zero init');
      }
      const [
        status,
        agentsData,
        workforceData,
        projectsData,
        projectsEnrichedData,
        echoStatus,
        echoHistory,
        logsData,
        doctor,
        inspect,
        aiStatus,
        providerStatus,
        worldStatus,
        directorData,
        templatesData,
        assetsData,
        coursesData,
        providersCatalog,
        qualityAuditsData,
      ] = await Promise.all([
        runZeroJson<Record<string, unknown>>(['status']),
        runZeroJson<{agents: unknown[]}>(['agents', 'list']),
        runZeroJson<Record<string, unknown>>(['agents', 'workforce']),
        runZeroJson<{projects: unknown[]}>(['project', 'list']),
        runZeroJson<{projects: unknown[]}>(['project', 'search']),
        runZeroJson<Record<string, unknown>>(['echo', 'status']),
        runZeroJson<{messages: unknown[]}>(['echo', 'history', '--limit', '40']),
        runZeroJson<{logs: unknown[]}>(['logs', '--limit', '40']),
        runZeroJson<Record<string, unknown>>(['doctor']),
        runZeroJson<Record<string, unknown>>(['evolution', 'inspect']),
        runZeroJson<Record<string, unknown>>(['ai', 'status']),
        runZeroJson<Record<string, unknown>>(['ai', 'provider', 'status']),
        runZeroJson<Record<string, unknown>>(['world', 'status']),
        runZeroJson<{runs: unknown[]}>(['director', 'list', '--limit', '12']),
        runZeroJson<{templates: unknown[]}>(['world', 'templates']),
        runZeroJson<{assets: unknown[]}>(['world', 'assets']),
        runZeroJson<{courses: unknown[]}>(['learn', 'list']),
        runZeroJson<Record<string, unknown>>(['providers', 'catalog']),
        runZeroJson<{audits: unknown[]}>(['quality', 'list']),
      ]);

      res.json({
        status,
        agents: agentsData.agents,
        workforce: workforceData,
        projects: projectsData.projects,
        projectsEnriched: projectsEnrichedData.projects,
        echoStatus,
        messages: echoHistory.messages,
        logs: logsData.logs,
        doctor,
        inspect,
        aiStatus,
        providerStatus,
        worldStatus,
        directorRuns: directorData.runs,
        sceneTemplates: templatesData.templates,
        assetRegistry: assetsData.assets,
        courses: coursesData.courses,
        providersCatalog,
        qualityAudits: qualityAuditsData.audits,
      });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to load studio snapshot';
      res.status(500).json({error: message});
    }
  });

  app.get('/api/projects/:projectId', async (req, res) => {
    const pid = req.params.projectId;
    if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(pid)) {
      res.status(400).json({error: 'Invalid project ID format.'});
      return;
    }
    try {
      const detail = await runZeroJson<Record<string, unknown>>(['project', 'show', pid]);
      if ('error' in detail) {
        res.status(404).json(detail);
        return;
      }
      res.json(detail);
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Failed to load project';
      res.status(500).json({error: message});
    }
  });

  if (process.env.NODE_ENV === 'production') {
    const distDir = path.join(ROOT_DIR, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  } else {
    const vitePromise = import('vite').then(({createServer: createViteServer}) =>
      createViteServer({
        server: {middlewareMode: true},
        appType: 'spa',
      })
    );
    app.use(async (req, res, next) => {
      try {
        const vite = await vitePromise;
        vite.middlewares(req, res, next);
      } catch (err) {
        next(err);
      }
    });
  }

  const port = Number(process.env.PORT) || 3000;
  app.listen(port, '0.0.0.0', () => {
    console.log(`ZERO CLI Bridge listening on http://localhost:${port}`);
  });
}

startServer().catch((err) => {
  console.error(err);
  process.exit(1);
});
