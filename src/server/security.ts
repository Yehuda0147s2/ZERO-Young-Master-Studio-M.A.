import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import type {NextFunction, Request, Response} from 'express';

export const SESSION_COOKIE_NAME = 'zero_bridge_session';
const DEFAULT_SESSION_TTL_MS = 12 * 60 * 60 * 1000;

export interface BridgeAuthRecord {
  version: number;
  salt: string;
  hash: string;
  createdAt: string;
}

export interface SessionClaims {
  jti: string;
  iat: number;
  exp: number;
}

export interface RateLimitResult {
  allowed: boolean;
  limit: number;
  remaining: number;
  retryAfterSec: number;
}

export class SlidingWindowRateLimiter {
  private readonly hits = new Map<string, number[]>();

  consume(key: string, limit: number, windowMs: number, now = Date.now()): RateLimitResult {
    const cutoff = now - windowMs;
    const prev = this.hits.get(key) ?? [];
    const active = prev.filter((ts) => ts > cutoff);

    if (active.length >= limit) {
      const oldest = active[0] ?? now;
      const retryAfterSec = Math.max(1, Math.ceil((oldest + windowMs - now) / 1000));
      this.hits.set(key, active);
      return {
        allowed: false,
        limit,
        remaining: 0,
        retryAfterSec,
      };
    }

    active.push(now);
    this.hits.set(key, active);
    return {
      allowed: true,
      limit,
      remaining: Math.max(0, limit - active.length),
      retryAfterSec: 0,
    };
  }
}

export function resolveBindHost(env: NodeJS.ProcessEnv = process.env): string {
  const configured = (env.ZERO_HOST ?? env.HOST ?? '').trim();
  return configured || '127.0.0.1';
}

function timingSafeTextEqual(a: string, b: string): boolean {
  const da = crypto.createHash('sha256').update(a, 'utf8').digest();
  const db = crypto.createHash('sha256').update(b, 'utf8').digest();
  return crypto.timingSafeEqual(da, db);
}

export function hashPasscode(passcode: string, saltHex?: string): {salt: string; hash: string} {
  const salt = saltHex ?? crypto.randomBytes(16).toString('hex');
  const derived = crypto.scryptSync(passcode, salt, 64).toString('hex');
  return {salt, hash: derived};
}

export function verifyPasscodeHash(passcode: string, record: BridgeAuthRecord): boolean {
  if (!record.salt || !record.hash) return false;
  try {
    const expected = Buffer.from(record.hash, 'hex');
    const actual = crypto.scryptSync(passcode, record.salt, 64);
    if (expected.length !== actual.length) return false;
    return crypto.timingSafeEqual(expected, actual);
  } catch {
    return false;
  }
}

export function parseCookieHeader(cookieHeader: string | undefined): Record<string, string> {
  if (!cookieHeader) return {};
  const result: Record<string, string> = {};
  for (const part of cookieHeader.split(';')) {
    const eqIdx = part.indexOf('=');
    if (eqIdx <= 0) continue;
    const key = part.slice(0, eqIdx).trim();
    const val = part.slice(eqIdx + 1).trim();
    if (key) {
      try {
        result[key] = decodeURIComponent(val);
      } catch {
        result[key] = val;
      }
    }
  }
  return result;
}

export function extractOriginHost(rawOrigin: string): string | null {
  try {
    return new URL(rawOrigin).host.toLowerCase();
  } catch {
    return null;
  }
}

export function buildAllowedOriginHosts(
  req: Pick<Request, 'headers'>,
  env: NodeJS.ProcessEnv = process.env
): Set<string> {
  const hosts = new Set<string>();
  const rawHost = req.headers.host;
  if (typeof rawHost === 'string' && rawHost.trim()) {
    hosts.add(rawHost.trim().toLowerCase());
  }
  const forwardedHost = req.headers['x-forwarded-host'];
  if (typeof forwardedHost === 'string' && forwardedHost.trim()) {
    for (const item of forwardedHost.split(',')) {
      const clean = item.trim().toLowerCase();
      if (clean) hosts.add(clean);
    }
  }
  if (env.APP_URL) {
    const appHost = extractOriginHost(env.APP_URL);
    if (appHost) hosts.add(appHost);
  }
  if (env.ZERO_ALLOWED_ORIGINS) {
    for (const item of env.ZERO_ALLOWED_ORIGINS.split(',')) {
      const originHost = extractOriginHost(item.trim());
      if (originHost) hosts.add(originHost);
    }
  }
  return hosts;
}

export function isRequestOriginAllowed(
  req: Pick<Request, 'headers' | 'method'>,
  env: NodeJS.ProcessEnv = process.env
): {allowed: boolean; originHeader: string | null; reason?: string} {
  const originHeader = typeof req.headers.origin === 'string' ? req.headers.origin.trim() : '';
  const refererHeader = typeof req.headers.referer === 'string' ? req.headers.referer.trim() : '';

  if (!originHeader) {
    if (refererHeader) {
      const refHost = extractOriginHost(refererHeader);
      const allowedHosts = buildAllowedOriginHosts(req, env);
      if (!refHost || !allowedHosts.has(refHost)) {
        return {allowed: false, originHeader: null, reason: 'Cross-origin Referer rejected.'};
      }
    }
    return {allowed: true, originHeader: null};
  }

  const originHost = extractOriginHost(originHeader);
  if (!originHost) {
    return {allowed: false, originHeader, reason: 'Malformed Origin header.'};
  }

  const allowedHosts = buildAllowedOriginHosts(req, env);
  if (!allowedHosts.has(originHost)) {
    return {allowed: false, originHeader, reason: `Origin "${originHeader}" is not permitted.`};
  }
  return {allowed: true, originHeader};
}

export class BridgeAuthManager {
  private readonly sessionSecret: Buffer;
  private readonly authFilePath: string;
  private readonly revokedTokens = new Set<string>();
  private readonly env: NodeJS.ProcessEnv;

  constructor(options: {rootDir: string; authFilePath?: string; env?: NodeJS.ProcessEnv}) {
    this.env = options.env ?? process.env;
    this.authFilePath =
      options.authFilePath ??
      this.env.ZERO_BRIDGE_AUTH_FILE ??
      path.join(options.rootDir, '.zero_bridge_auth.json');
    const configuredSecret = (this.env.ZERO_SESSION_SECRET ?? '').trim();
    this.sessionSecret = configuredSecret
      ? crypto.createHash('sha256').update(configuredSecret, 'utf8').digest()
      : crypto.randomBytes(32);
  }

  getEnvPasscode(): string {
    return (this.env.ZERO_BRIDGE_TOKEN ?? '').trim();
  }

  readStoredRecord(): BridgeAuthRecord | null {
    if (!fs.existsSync(this.authFilePath)) return null;
    try {
      const raw = fs.readFileSync(this.authFilePath, 'utf8');
      const parsed = JSON.parse(raw) as Partial<BridgeAuthRecord>;
      if (typeof parsed.salt === 'string' && typeof parsed.hash === 'string') {
        return {
          version: Number(parsed.version ?? 1),
          salt: parsed.salt,
          hash: parsed.hash,
          createdAt: String(parsed.createdAt ?? ''),
        };
      }
    } catch {
      return null;
    }
    return null;
  }

  getAuthStatus(): {envConfigured: boolean; setupRequired: boolean} {
    const envPass = this.getEnvPasscode();
    if (envPass) {
      return {envConfigured: true, setupRequired: false};
    }
    const stored = this.readStoredRecord();
    return {envConfigured: false, setupRequired: stored === null};
  }

  claimInitialPasscode(passcode: string): {ok: true} | {ok: false; status: number; error: string} {
    const status = this.getAuthStatus();
    if (!status.setupRequired) {
      return {ok: false, status: 409, error: 'Bridge passcode is already configured.'};
    }
    if (typeof passcode !== 'string' || passcode.length < 6 || passcode.length > 128) {
      return {ok: false, status: 400, error: 'Passcode must be between 6 and 128 characters.'};
    }

    const {salt, hash} = hashPasscode(passcode);
    const payload: BridgeAuthRecord = {
      version: 1,
      salt,
      hash,
      createdAt: new Date().toISOString(),
    };
    fs.mkdirSync(path.dirname(this.authFilePath), {recursive: true});
    try {
      fs.writeFileSync(this.authFilePath, JSON.stringify(payload, null, 2) + '\n', {
        encoding: 'utf8',
        mode: 0o600,
        flag: 'wx',
      });
    } catch (err: unknown) {
      const code = (err as {code?: string}).code;
      if (code === 'EEXIST') {
        return {ok: false, status: 409, error: 'Bridge passcode is already configured.'};
      }
      throw err;
    }
    return {ok: true};
  }

  verifySubmittedPasscode(passcode: string): boolean {
    if (typeof passcode !== 'string' || !passcode) return false;
    const envPass = this.getEnvPasscode();
    if (envPass) {
      return timingSafeTextEqual(passcode, envPass);
    }
    const stored = this.readStoredRecord();
    if (!stored) return false;
    return verifyPasscodeHash(passcode, stored);
  }

  issueSessionToken(ttlMs = DEFAULT_SESSION_TTL_MS): {token: string; expiresAt: number} {
    const now = Date.now();
    const claims: SessionClaims = {
      jti: crypto.randomBytes(16).toString('hex'),
      iat: now,
      exp: now + ttlMs,
    };
    const payloadB64 = Buffer.from(JSON.stringify(claims), 'utf8').toString('base64url');
    const sigB64 = crypto
      .createHmac('sha256', this.sessionSecret)
      .update(payloadB64)
      .digest('base64url');
    return {
      token: `${payloadB64}.${sigB64}`,
      expiresAt: claims.exp,
    };
  }

  verifySessionToken(token: string): SessionClaims | null {
    if (typeof token !== 'string' || !token.includes('.')) return null;
    const parts = token.split('.');
    if (parts.length !== 2) return null;
    const [payloadB64, sigB64] = parts;
    if (!payloadB64 || !sigB64) return null;

    const expectedSig = crypto
      .createHmac('sha256', this.sessionSecret)
      .update(payloadB64)
      .digest('base64url');
    if (!timingSafeTextEqual(sigB64, expectedSig)) {
      return null;
    }

    try {
      const claims = JSON.parse(Buffer.from(payloadB64, 'base64url').toString('utf8')) as SessionClaims;
      if (!claims || typeof claims.jti !== 'string' || typeof claims.exp !== 'number') {
        return null;
      }
      if (this.revokedTokens.has(claims.jti)) {
        return null;
      }
      if (Date.now() >= claims.exp) {
        return null;
      }
      return claims;
    } catch {
      return null;
    }
  }

  revokeSessionToken(token: string): void {
    const claims = this.verifySessionToken(token);
    if (claims) {
      this.revokedTokens.add(claims.jti);
    }
  }

  extractRequestCredentials(req: Pick<Request, 'headers'>): {
    token: string | null;
    source: 'bearer' | 'cookie' | null;
  } {
    const authHeader = req.headers.authorization;
    if (typeof authHeader === 'string' && authHeader.startsWith('Bearer ')) {
      const bearer = authHeader.slice(7).trim();
      if (bearer) {
        return {token: bearer, source: 'bearer'};
      }
    }
    const cookies = parseCookieHeader(req.headers.cookie);
    if (cookies[SESSION_COOKIE_NAME]) {
      return {token: cookies[SESSION_COOKIE_NAME], source: 'cookie'};
    }
    return {token: null, source: null};
  }
}

export function applySecurityHeaders(_req: Request, res: Response, next: NextFunction): void {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('Referrer-Policy', 'no-referrer');
  res.setHeader('Cross-Origin-Resource-Policy', 'same-origin');
  res.setHeader('Permissions-Policy', 'camera=(), microphone=(), geolocation=()');
  res.setHeader(
    'Content-Security-Policy',
    "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self' ws: wss:; font-src 'self' data: https://fonts.gstatic.com; frame-ancestors 'self' https://aistudio.google.com https://*.google.com;"
  );
  next();
}

function isHttpsRequest(req: Request): boolean {
  if (req.secure) return true;
  const proto = req.headers['x-forwarded-proto'];
  if (typeof proto !== 'string') return false;
  return proto.split(',')[0]?.trim().toLowerCase() === 'https';
}

export function setSessionCookie(req: Request, res: Response, token: string): void {
  const isHttps = isHttpsRequest(req);
  const attrs = [
    `${SESSION_COOKIE_NAME}=${encodeURIComponent(token)}`,
    'Path=/',
    'HttpOnly',
    'Max-Age=43200',
  ];
  if (isHttps) {
    attrs.push('Secure', 'SameSite=None', 'Partitioned');
  } else {
    attrs.push('SameSite=Lax');
  }
  res.setHeader('Set-Cookie', attrs.join('; '));
}

export function clearSessionCookie(req: Request, res: Response): void {
  const isHttps = isHttpsRequest(req);
  const attrs = [
    `${SESSION_COOKIE_NAME}=`,
    'Path=/',
    'HttpOnly',
    'Max-Age=0',
  ];
  if (isHttps) {
    attrs.push('Secure', 'SameSite=None', 'Partitioned');
  } else {
    attrs.push('SameSite=Lax');
  }
  res.setHeader('Set-Cookie', attrs.join('; '));
}
