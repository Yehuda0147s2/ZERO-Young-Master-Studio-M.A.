import {execFile} from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import {promisify} from 'node:util';
import express, {type Express, type Request, type Response} from 'express';
import {parseSafeZeroCommand} from '../lib/cliParser.ts';
import {
  BridgeAuthManager,
  SlidingWindowRateLimiter,
  applySecurityHeaders,
  clearSessionCookie,
  isRequestOriginAllowed,
  setSessionCookie,
} from './security.ts';

const execFileAsync = promisify(execFile);

export interface CliExecResult {
  ok: boolean;
  exitCode: number;
  stdout: string;
  stderr: string;
  durationMs: number;
  command: string;
}

export interface BridgeAppOptions {
  rootDir?: string;
  studioDir?: string;
  authFilePath?: string;
  env?: NodeJS.ProcessEnv;
  runZeroArgsOverride?: (args: string[], displayCommand: string) => Promise<CliExecResult>;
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

const VALID_ID_RE = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const VALID_AGENT_ID_RE = /^[A-Z0-9_]{2,32}$/;
const VALID_TAG_RE = /^[A-Za-z0-9 _-]{1,40}$/;
const ALLOWED_PROVIDERS = new Set(['ollama', 'llama.cpp', 'remote-ollama', 'local-ollama']);
const ALLOWED_FALLBACKS = new Set(['ollama', 'llama.cpp', 'none']);

function sanitizeSingleLine(value: unknown, maxLen: number): string | null {
  if (typeof value !== 'string') return null;
  const clean = value.replace(/[\0\r\n]/g, ' ').trim();
  if (!clean || clean.length > maxLen) return null;
  return clean;
}

export function resolveConfinedArtifactPath(studioDir: string, relPath: string): string | null {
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
  const projectsBase = path.resolve(studioDir, 'projects');
  const outputBase = path.resolve(studioDir, 'output');
  const candidate = path.resolve(studioDir, normalized);
  if (candidate.startsWith(projectsBase + path.sep) || candidate.startsWith(outputBase + path.sep)) {
    return candidate;
  }
  return null;
}

export function createBridgeApp(options: BridgeAppOptions = {}): {
  app: Express;
  rootDir: string;
  studioDir: string;
  auth: BridgeAuthManager;
} {
  const rootDir = path.resolve(options.rootDir ?? process.cwd());
  const studioDir = path.resolve(options.studioDir ?? path.join(rootDir, 'ZERO_YOUNG_MASTER_STUDIO'));
  const cliEntrypoint = path.join(studioDir, 'cli', 'main.py');
  const env = options.env ?? process.env;

  const auth = new BridgeAuthManager({
    rootDir,
    authFilePath: options.authFilePath,
    env,
  });
  const limiter = new SlidingWindowRateLimiter();

  const runZeroArgs =
    options.runZeroArgsOverride ??
    (async (args: string[], displayCommand: string): Promise<CliExecResult> => {
      const started = Date.now();
      try {
        const {stdout, stderr} = await execFileAsync('python3', [cliEntrypoint, ...args], {
          cwd: studioDir,
          timeout: 90000,
          maxBuffer: 4 * 1024 * 1024,
          env: {
            ...env,
            ZERO_HOME: studioDir,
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
    });

  async function runZeroJson<T>(args: string[]): Promise<T> {
    const res = await runZeroArgs(['--json', ...args], `zero --json ${args.join(' ')}`);
    if (!res.ok && !res.stdout.trim()) {
      throw new Error(res.stderr || `Command failed: ${res.command}`);
    }
    return JSON.parse(res.stdout) as T;
  }

  function sanitizePublicText(raw: string): string {
    return raw
      .replaceAll(studioDir, '<studio>')
      .replaceAll(rootDir, '<workspace>')
      .replace(/(?:\/[A-Za-z0-9._-]+){3,}/g, '<path>')
      .replace(/(Bearer\s+)[A-Za-z0-9._-]+/gi, '$1<redacted>')
      .slice(0, 400);
  }

  function sanitizePublicError(err: unknown, fallback: string): string {
    const raw = err instanceof Error ? err.message : fallback;
    return sanitizePublicText(raw || fallback);
  }

  function sendCliMutationResult(res: Response, payload: Record<string, unknown>, successStatus = 200): void {
    if ('error' in payload && typeof payload.error === 'string') {
      const lower = payload.error.toLowerCase();
      const status = lower.includes('not found') || lower.includes('unknown') ? 404 : 400;
      res.status(status).json({...payload, error: sanitizePublicText(payload.error)});
      return;
    }
    res.status(successStatus).json(payload);
  }

  const app = express();
  app.disable('x-powered-by');
  app.set('trust proxy', 1);
  app.use(applySecurityHeaders);
  app.use(express.json({limit: '128kb'}));

  // Malformed JSON error safety
  app.use((err: unknown, _req: Request, res: Response, next: express.NextFunction) => {
    const parseErr = err as {type?: string; status?: number};
    if (parseErr?.type === 'entity.parse.failed') {
      res.status(400).json({error: 'Invalid JSON request body.'});
      return;
    }
    if (parseErr?.type === 'entity.too.large') {
      res.status(413).json({error: 'Request payload too large.'});
      return;
    }
    next(err);
  });

  // Strict origin validation & CORS for /api/* (no wildcard on authenticated routes)
  app.use('/api', (req, res, next) => {
    const originCheck = isRequestOriginAllowed(req, env);
    if (!originCheck.allowed) {
      res.status(403).json({error: originCheck.reason ?? 'Origin not allowed.'});
      return;
    }
    if (originCheck.originHeader) {
      res.setHeader('Access-Control-Allow-Origin', originCheck.originHeader);
      res.setHeader('Vary', 'Origin');
      res.setHeader('Access-Control-Allow-Credentials', 'true');
      res.setHeader('Access-Control-Allow-Headers', 'Content-Type, Authorization');
      res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
    }
    if (req.method === 'OPTIONS') {
      res.status(204).end();
      return;
    }
    next();
  });

  function rateLimitMiddleware(bucket: string, maxRequests: number, windowMs = 60_000) {
    return (req: Request, res: Response, next: express.NextFunction) => {
      const clientIp = req.ip || req.socket.remoteAddress || 'loopback';
      const verdict = limiter.consume(`${bucket}:${clientIp}`, maxRequests, windowMs);
      res.setHeader('X-RateLimit-Limit', String(verdict.limit));
      res.setHeader('X-RateLimit-Remaining', String(verdict.remaining));
      if (!verdict.allowed) {
        res.setHeader('Retry-After', String(verdict.retryAfterSec));
        res.status(429).json({
          error: 'Rate limit exceeded. Please wait before retrying.',
          retryAfterSec: verdict.retryAfterSec,
        });
        return;
      }
      next();
    };
  }

  function requireAuth(req: Request, res: Response, next: express.NextFunction): void {
    const creds = auth.extractRequestCredentials(req);
    const claims = creds.token ? auth.verifySessionToken(creds.token) : null;
    if (!claims) {
      const status = auth.getAuthStatus();
      res.status(401).json({
        error: 'Authentication required.',
        ...status,
      });
      return;
    }
    const isMutating = !['GET', 'HEAD', 'OPTIONS'].includes(req.method.toUpperCase());
    if (isMutating && creds.source === 'cookie') {
      const hasOrigin = Boolean(req.headers.origin || req.headers.referer);
      if (!hasOrigin) {
        res.status(403).json({error: 'Origin header required for cookie-authenticated mutations.'});
        return;
      }
    }
    next();
  }

  // ---- Public Health & Auth Endpoints ----

  app.get('/api/health', (_req, res) => {
    const status = auth.getAuthStatus();
    res.json({
      ok: true,
      version: '2.0.1',
      studioDirExists: fs.existsSync(cliEntrypoint),
      authRequired: true,
      ...status,
    });
  });

  app.get('/api/auth/status', rateLimitMiddleware('auth-read', 120), (req, res) => {
    const creds = auth.extractRequestCredentials(req);
    const claims = creds.token ? auth.verifySessionToken(creds.token) : null;
    const status = auth.getAuthStatus();
    res.json({
      authenticated: Boolean(claims),
      expiresAt: claims?.exp ?? null,
      ...status,
    });
  });

  app.post('/api/auth/setup', rateLimitMiddleware('auth-write', 20), (req, res) => {
    const passcode = typeof req.body?.passcode === 'string' ? req.body.passcode : '';
    const claimed = auth.claimInitialPasscode(passcode);
    if (!claimed.ok) {
      res.status(claimed.status).json({ok: false, error: claimed.error});
      return;
    }
    const session = auth.issueSessionToken();
    setSessionCookie(req, res, session.token);
    res.status(201).json({
      ok: true,
      token: session.token,
      expiresAt: session.expiresAt,
      ...auth.getAuthStatus(),
    });
  });

  app.post('/api/auth/login', rateLimitMiddleware('auth-write', 20), (req, res) => {
    const status = auth.getAuthStatus();
    if (status.setupRequired) {
      res.status(409).json({
        ok: false,
        error: 'Initial studio passcode has not been configured yet.',
        setupRequired: true,
      });
      return;
    }
    const passcode = typeof req.body?.passcode === 'string' ? req.body.passcode : '';
    if (!auth.verifySubmittedPasscode(passcode)) {
      res.status(401).json({ok: false, error: 'Invalid studio passcode.'});
      return;
    }
    const session = auth.issueSessionToken();
    setSessionCookie(req, res, session.token);
    res.json({
      ok: true,
      token: session.token,
      expiresAt: session.expiresAt,
      ...status,
    });
  });

  app.post('/api/auth/logout', rateLimitMiddleware('auth-write', 60), (req, res) => {
    const creds = auth.extractRequestCredentials(req);
    if (creds.token) {
      auth.revokeSessionToken(creds.token);
    }
    clearSessionCookie(req, res);
    res.json({ok: true});
  });

  // ---- Authenticated Studio & CLI Bridge Endpoints ----

  app.post('/api/cli', requireAuth, rateLimitMiddleware('cli-write', 60), async (req, res) => {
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
    res.json({
      ...result,
      stderr: result.stderr ? sanitizePublicText(result.stderr) : '',
    });
  });

  app.get('/api/world', requireAuth, rateLimitMiddleware('read', 240), async (_req, res) => {
    try {
      const worldStatus = await runZeroJson<Record<string, unknown>>(['world', 'status']);
      res.json(worldStatus);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to load studio world')});
    }
  });

  app.get('/api/artifact', requireAuth, rateLimitMiddleware('read', 240), (req, res) => {
    const relPath = typeof req.query.path === 'string' ? req.query.path : '';
    const resolved = resolveConfinedArtifactPath(studioDir, relPath);
    if (!resolved) {
      res.status(403).json({error: 'Artifact path must remain inside project outputs/ or output/.'});
      return;
    }
    if (!fs.existsSync(resolved) || !fs.statSync(resolved).isFile()) {
      res.status(404).json({error: 'Artifact file not found.'});
      return;
    }
    try {
      const realCandidate = fs.realpathSync(resolved);
      const realStudio = fs.realpathSync(studioDir);
      const allowedRoots = [path.join(realStudio, 'projects'), path.join(realStudio, 'output')];
      if (!allowedRoots.some((base) => realCandidate.startsWith(base + path.sep))) {
        res.status(403).json({error: 'Symlink escape outside confined artifact directories is forbidden.'});
        return;
      }
    } catch {
      res.status(404).json({error: 'Artifact file not found.'});
      return;
    }
    const ext = path.extname(resolved).toLowerCase();
    const mime = ARTIFACT_MIME_BY_EXT[ext] ?? 'application/octet-stream';
    res.type(mime);
    if (ext === '.html' || ext === '.svg') {
      res.setHeader('Content-Security-Policy', "default-src 'none'; style-src 'unsafe-inline'; sandbox");
    }
    if (req.query.download === '1') {
      res.download(resolved, path.basename(resolved));
      return;
    }
    res.sendFile(resolved);
  });

  app.get('/api/snapshot', requireAuth, rateLimitMiddleware('read', 120), async (_req, res) => {
    try {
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
      res.status(500).json({error: sanitizePublicError(err, 'Failed to load studio snapshot')});
    }
  });

  // ---- Validated REST Boundaries: Projects, Agents, Providers ----

  app.get('/api/projects', requireAuth, rateLimitMiddleware('read', 240), async (req, res) => {
    const query = typeof req.query.q === 'string' ? req.query.q.slice(0, 120) : '';
    const tag = typeof req.query.tag === 'string' ? req.query.tag.trim() : '';
    if (tag && !VALID_TAG_RE.test(tag)) {
      res.status(400).json({error: 'Invalid tag filter format.'});
      return;
    }
    const activeOnly = req.query.activeOnly === '1' || req.query.activeOnly === 'true';
    const args = ['project', 'search'];
    if (query) args.push('--query', query);
    if (tag) args.push('--tag', tag);
    if (activeOnly) args.push('--active-only');

    try {
      const data = await runZeroJson<Record<string, unknown>>(args);
      res.json(data);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to list projects.')});
    }
  });

  app.post('/api/projects', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const title = sanitizeSingleLine(req.body?.title, 120);
    if (!title) {
      res.status(400).json({error: 'Project title is required (1-120 characters).'});
      return;
    }
    let objective: string | null = null;
    if (req.body?.objective !== undefined) {
      objective = sanitizeSingleLine(req.body.objective, 1000);
      if (!objective) {
        res.status(400).json({error: 'Objective must be a non-empty string up to 1000 characters.'});
        return;
      }
    }
    const args = ['project', 'create', title];
    if (objective) args.push('--objective', objective);
    try {
      const created = await runZeroJson<Record<string, unknown>>(args);
      sendCliMutationResult(res, created, 201);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to create project.')});
    }
  });

  app.get('/api/projects/:projectId', requireAuth, rateLimitMiddleware('read', 240), async (req, res) => {
    const pid = req.params.projectId;
    if (!VALID_ID_RE.test(pid)) {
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
      res.status(500).json({error: sanitizePublicError(err, 'Failed to load project.')});
    }
  });

  app.post('/api/projects/:projectId/run', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const pid = req.params.projectId;
    if (!VALID_ID_RE.test(pid)) {
      res.status(400).json({error: 'Invalid project ID format.'});
      return;
    }
    try {
      const result = await runZeroJson<Record<string, unknown>>(['project', 'run', pid]);
      sendCliMutationResult(res, result);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to run project.')});
    }
  });

  app.post('/api/projects/:projectId/tags', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const pid = req.params.projectId;
    if (!VALID_ID_RE.test(pid)) {
      res.status(400).json({error: 'Invalid project ID format.'});
      return;
    }
    const tag = sanitizeSingleLine(req.body?.tag, 40);
    if (!tag || !VALID_TAG_RE.test(tag)) {
      res.status(400).json({error: 'Invalid tag format (1-40 alphanumeric/underscore/hyphen characters).'});
      return;
    }
    try {
      const updated = await runZeroJson<Record<string, unknown>>(['project', 'tag', pid, tag]);
      sendCliMutationResult(res, updated);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to tag project.')});
    }
  });

  app.post('/api/projects/:projectId/archive', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const pid = req.params.projectId;
    if (!VALID_ID_RE.test(pid)) {
      res.status(400).json({error: 'Invalid project ID format.'});
      return;
    }
    if (req.body?.archived !== undefined && typeof req.body.archived !== 'boolean') {
      res.status(400).json({error: 'Field "archived" must be a boolean.'});
      return;
    }
    const action = req.body?.archived === false ? 'unarchive' : 'archive';
    try {
      const updated = await runZeroJson<Record<string, unknown>>(['project', action, pid]);
      sendCliMutationResult(res, updated);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to update archive state.')});
    }
  });

  app.get('/api/agents', requireAuth, rateLimitMiddleware('read', 240), async (_req, res) => {
    try {
      const workforce = await runZeroJson<Record<string, unknown>>(['agents', 'workforce']);
      res.json(workforce);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to fetch agents.')});
    }
  });

  async function executeAgentRun(rawAgentId: string, req: Request, res: Response): Promise<void> {
    const agentId = rawAgentId.trim().toUpperCase();
    if (!VALID_AGENT_ID_RE.test(agentId)) {
      res.status(400).json({error: 'Invalid agent ID format.'});
      return;
    }
    let objective: string | null = null;
    if (req.body?.objective !== undefined) {
      objective = sanitizeSingleLine(req.body.objective, 1000);
      if (!objective) {
        res.status(400).json({error: 'Objective must be a non-empty string up to 1000 characters.'});
        return;
      }
    }
    const args = ['agents', 'run', agentId];
    if (objective) args.push('--objective', objective);
    try {
      const result = await runZeroJson<Record<string, unknown>>(args);
      sendCliMutationResult(res, result);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to run agent.')});
    }
  }

  app.post('/api/agents/run', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const rawAgentId = typeof req.body?.agentId === 'string' ? req.body.agentId : '';
    await executeAgentRun(rawAgentId, req, res);
  });

  app.post('/api/agents/:agentId/run', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    await executeAgentRun(req.params.agentId, req, res);
  });

  app.post('/api/agents/:agentId/think', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const agentId = req.params.agentId.toUpperCase();
    if (!VALID_AGENT_ID_RE.test(agentId)) {
      res.status(400).json({error: 'Invalid agent ID format.'});
      return;
    }
    const prompt = sanitizeSingleLine(req.body?.prompt, 2000);
    if (!prompt) {
      res.status(400).json({error: 'Prompt is required (1-2000 characters).'});
      return;
    }
    const projectId = req.body?.projectId;
    if (projectId !== undefined && (typeof projectId !== 'string' || !VALID_ID_RE.test(projectId))) {
      res.status(400).json({error: 'Invalid projectId format.'});
      return;
    }
    const args = ['agent', 'think', agentId, prompt];
    if (typeof projectId === 'string') args.push('--project', projectId);
    try {
      const result = await runZeroJson<Record<string, unknown>>(args);
      sendCliMutationResult(res, result);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to invoke agent reasoning.')});
    }
  });

  app.get('/api/providers', requireAuth, rateLimitMiddleware('read', 120), async (req, res) => {
    const probe = req.query.probe === '1' || req.query.probe === 'true';
    try {
      const [status, catalog] = await Promise.all([
        runZeroJson<Record<string, unknown>>(['ai', 'provider', 'status']),
        runZeroJson<Record<string, unknown>>(probe ? ['providers', 'catalog', '--probe'] : ['providers', 'catalog']),
      ]);
      res.json({status, catalog});
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to load providers.')});
    }
  });

  app.post('/api/providers/active', requireAuth, rateLimitMiddleware('api-write', 60), async (req, res) => {
    const provider = typeof req.body?.provider === 'string' ? req.body.provider.trim() : '';
    if (!ALLOWED_PROVIDERS.has(provider)) {
      res.status(400).json({
        error: `Unsupported provider "${provider}". Allowed: ${Array.from(ALLOWED_PROVIDERS).join(', ')}.`,
      });
      return;
    }
    const fallback = req.body?.fallback;
    if (fallback !== undefined && (typeof fallback !== 'string' || !ALLOWED_FALLBACKS.has(fallback))) {
      res.status(400).json({
        error: `Unsupported fallback provider "${String(fallback)}". Allowed: ${Array.from(ALLOWED_FALLBACKS).join(', ')}.`,
      });
      return;
    }
    const args = ['ai', 'provider', 'set', provider];
    if (typeof fallback === 'string') args.push('--fallback', fallback);
    try {
      const updated = await runZeroJson<Record<string, unknown>>(args);
      sendCliMutationResult(res, updated);
    } catch (err: unknown) {
      res.status(500).json({error: sanitizePublicError(err, 'Failed to set active provider.')});
    }
  });

  return {app, rootDir, studioDir, auth};
}
