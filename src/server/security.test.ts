import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import {createBridgeApp, type CliExecResult} from './app.ts';
import {BridgeAuthManager, resolveBindHost} from './security.ts';

async function withTestServer(
  options: {env?: NodeJS.ProcessEnv} = {},
  fn: (baseUrl: string, recordedCalls: string[][], studioDir: string, tmpDir: string) => Promise<void>
): Promise<void> {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'zero-bridge-test-'));
  const studioDir = path.join(tmpDir, 'ZERO_YOUNG_MASTER_STUDIO');
  fs.mkdirSync(path.join(studioDir, 'output'), {recursive: true});
  const authFilePath = path.join(tmpDir, '.zero_bridge_auth.json');
  const recordedCalls: string[][] = [];

  const {app} = createBridgeApp({
    rootDir: tmpDir,
    studioDir,
    authFilePath,
    env: options.env ?? {},
    runZeroArgsOverride: async (args: string[], displayCommand: string): Promise<CliExecResult> => {
      recordedCalls.push(args);
      if (args.includes('PRJ-MISSING')) {
        return {
          ok: false,
          exitCode: 2,
          stdout: JSON.stringify({error: 'Unknown project PRJ-MISSING'}),
          stderr: '',
          durationMs: 1,
          command: displayCommand,
        };
      }
      const body = JSON.stringify({
        ok: true,
        args,
        projects: [{project_id: 'PRJ-TEST01', title: 'Test Project'}],
        project: {project_id: 'PRJ-TEST01', title: 'Test Project'},
        tasks: [],
        core_count: 10,
        specialist_count: 15,
        total_workforce: 25,
        active_provider: 'ollama',
        providers: [],
      });
      return {
        ok: true,
        exitCode: 0,
        stdout: body,
        stderr: '',
        durationMs: 1,
        command: displayCommand,
      };
    },
  });

  const server = http.createServer(app);
  await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address === 'object');
  const baseUrl = `http://127.0.0.1:${address.port}`;

  try {
    await fn(baseUrl, recordedCalls, studioDir, tmpDir);
  } finally {
    await new Promise<void>((resolve) => server.close(() => resolve()));
    fs.rmSync(tmpDir, {recursive: true, force: true});
  }
}

test('resolveBindHost defaults to 127.0.0.1 unless overridden', () => {
  assert.equal(resolveBindHost({}), '127.0.0.1');
  assert.equal(resolveBindHost({HOST: '0.0.0.0'}), '0.0.0.0');
  assert.equal(resolveBindHost({ZERO_HOST: 'localhost', HOST: '0.0.0.0'}), 'localhost');
});

test('Express bridge enforces auth, headers, origin checks, rate limits, artifact confinement, and REST status codes', async () => {
  await withTestServer({}, async (baseUrl, recordedCalls, studioDir, tmpDir) => {
    // 1. Public health + security headers
    const healthRes = await fetch(`${baseUrl}/api/health`);
    assert.equal(healthRes.status, 200);
    assert.equal(healthRes.headers.get('x-content-type-options'), 'nosniff');
    assert.equal(healthRes.headers.get('referrer-policy'), 'no-referrer');
    assert.equal(healthRes.headers.get('cross-origin-resource-policy'), 'same-origin');
    assert.ok(healthRes.headers.get('content-security-policy')?.includes("default-src 'self'"));
    assert.equal(healthRes.headers.get('x-powered-by'), null);
    assert.equal(healthRes.headers.get('access-control-allow-origin'), null);

    // 2. Unauthenticated protected endpoints reject with 401
    for (const [method, url] of [
      ['GET', `${baseUrl}/api/snapshot`],
      ['GET', `${baseUrl}/api/world`],
      ['GET', `${baseUrl}/api/artifact?path=output/demo.html`],
      ['GET', `${baseUrl}/api/projects`],
      ['GET', `${baseUrl}/api/agents`],
      ['GET', `${baseUrl}/api/providers`],
      ['POST', `${baseUrl}/api/cli`],
    ] as const) {
      const unauth = await fetch(url, {method});
      assert.equal(unauth.status, 401, `Expected 401 for ${method} ${url}`);
    }

    // 3. First-run passcode setup (reject short, succeed valid, lock second claim)
    const weakSetup = await fetch(`${baseUrl}/api/auth/setup`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({passcode: '123'}),
    });
    assert.equal(weakSetup.status, 400);

    const setupRes = await fetch(`${baseUrl}/api/auth/setup`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Forwarded-Proto': 'https, http',
      },
      body: JSON.stringify({passcode: 'ephemeral-test-passcode'}),
    });
    assert.equal(setupRes.status, 201);
    const setupJson = (await setupRes.json()) as {ok: boolean; token: string};
    assert.equal(setupJson.ok, true);
    assert.ok(setupJson.token.length > 20);
    const setCookie = setupRes.headers.get('set-cookie') ?? '';
    assert.ok(setCookie.includes('HttpOnly'));
    assert.ok(setCookie.includes('Secure'));
    assert.ok(setCookie.includes('SameSite=None'));

    const replaySetup = await fetch(`${baseUrl}/api/auth/setup`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({passcode: 'another-passcode'}),
    });
    assert.equal(replaySetup.status, 409);

    // 4. Cross-origin request is blocked with 403
    const evilOriginRes = await fetch(`${baseUrl}/api/projects`, {
      headers: {
        Origin: 'https://evil.example',
        Authorization: `Bearer ${setupJson.token}`,
      },
    });
    assert.equal(evilOriginRes.status, 403);
    assert.equal(evilOriginRes.headers.get('access-control-allow-origin'), null);

    // 5. Cookie-only mutation without Origin/Referer is blocked with 403
    const cookieVal = setCookie.split(';')[0];
    const csrfMutation = await fetch(`${baseUrl}/api/projects`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Cookie: cookieVal,
      },
      body: JSON.stringify({title: 'CSRF Attempt'}),
    });
    assert.equal(csrfMutation.status, 403);

    // 6. Artifact symlink confinement & HTML sandbox CSP
    const outsideSecret = path.join(tmpDir, 'outside_secret.txt');
    fs.writeFileSync(outsideSecret, 'SECRET_DATA', 'utf8');
    const symlinkArtifact = path.join(studioDir, 'output', 'escape.txt');
    fs.symlinkSync(outsideSecret, symlinkArtifact);
    const htmlArtifact = path.join(studioDir, 'output', 'preview.html');
    fs.writeFileSync(htmlArtifact, '<h1>Safe Preview</h1>', 'utf8');

    const authHeaders = {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${setupJson.token}`,
    };

    const symlinkRes = await fetch(`${baseUrl}/api/artifact?path=output/escape.txt`, {headers: authHeaders});
    assert.equal(symlinkRes.status, 403);

    const htmlRes = await fetch(`${baseUrl}/api/artifact?path=output/preview.html`, {headers: authHeaders});
    assert.equal(htmlRes.status, 200);
    assert.ok(htmlRes.headers.get('content-security-policy')?.includes('sandbox'));

    // 7. Validated REST boundaries with Bearer token and 404/400 mapping
    const badProject = await fetch(`${baseUrl}/api/projects`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({title: ''}),
    });
    assert.equal(badProject.status, 400);

    const createProj = await fetch(`${baseUrl}/api/projects`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({title: 'Clean Architecture Video', objective: 'Explain DAG pipelines'}),
    });
    assert.equal(createProj.status, 201);

    const missingRun = await fetch(`${baseUrl}/api/projects/PRJ-MISSING/run`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({}),
    });
    assert.equal(missingRun.status, 404);

    const badId = await fetch(`${baseUrl}/api/projects/invalid$id/run`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({}),
    });
    assert.equal(badId.status, 400);

    const tagProj = await fetch(`${baseUrl}/api/projects/PRJ-TEST01/tags`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({tag: 'education_2026'}),
    });
    assert.equal(tagProj.status, 200);

    // Cookie-backed media streaming works without Bearer headers (native <video>/<audio>/<img>)
    const cookieHtmlRes = await fetch(`${baseUrl}/api/artifact?path=output/preview.html`, {
      headers: {Cookie: cookieVal},
    });
    assert.equal(cookieHtmlRes.status, 200);

    // Agents REST (both /api/agents/run and /api/agents/:agentId/run)
    const badAgent = await fetch(`${baseUrl}/api/agents/bad-agent!/run`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({}),
    });
    assert.equal(badAgent.status, 400);

    const badAgentBody = await fetch(`${baseUrl}/api/agents/run`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({agentId: 'bad-agent!'}),
    });
    assert.equal(badAgentBody.status, 400);

    const goodAgentBody = await fetch(`${baseUrl}/api/agents/run`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({agentId: 'NOVA', objective: 'Research curriculum'}),
    });
    assert.equal(goodAgentBody.status, 200);

    const agentThink = await fetch(`${baseUrl}/api/agents/NOVA/think`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({prompt: 'Outline AI lesson objectives'}),
    });
    assert.equal(agentThink.status, 200);

    // Providers REST
    const badProvider = await fetch(`${baseUrl}/api/providers/active`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({provider: 'malicious-exec'}),
    });
    assert.equal(badProvider.status, 400);

    const setProvider = await fetch(`${baseUrl}/api/providers/active`, {
      method: 'POST',
      headers: authHeaders,
      body: JSON.stringify({provider: 'ollama', fallback: 'llama.cpp'}),
    });
    assert.equal(setProvider.status, 200);

    const getProviders = await fetch(`${baseUrl}/api/providers`, {headers: authHeaders});
    assert.equal(getProviders.status, 200);

    assert.ok(recordedCalls.some((c) => c[1] === 'project' && c[2] === 'create'));
    assert.ok(recordedCalls.some((c) => c[1] === 'agent' && c[2] === 'think'));
    assert.ok(recordedCalls.some((c) => c[1] === 'ai' && c[2] === 'provider' && c[3] === 'set'));

    // 8. Logout revokes Bearer token
    const logoutRes = await fetch(`${baseUrl}/api/auth/logout`, {
      method: 'POST',
      headers: authHeaders,
    });
    assert.equal(logoutRes.status, 200);

    const postLogout = await fetch(`${baseUrl}/api/agents`, {headers: authHeaders});
    assert.equal(postLogout.status, 401);
  });
});

test('Express bridge enforces ZERO_BRIDGE_TOKEN and rate limits repeated login attempts', async () => {
  await withTestServer({env: {ZERO_BRIDGE_TOKEN: 'ephemeral-env-token-only'}}, async (baseUrl) => {
    const setupDisabled = await fetch(`${baseUrl}/api/auth/setup`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({passcode: 'override-attempt'}),
    });
    assert.equal(setupDisabled.status, 409);

    const badLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({passcode: 'wrong'}),
    });
    assert.equal(badLogin.status, 401);

    const goodLogin = await fetch(`${baseUrl}/api/auth/login`, {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({passcode: 'ephemeral-env-token-only'}),
    });
    assert.equal(goodLogin.status, 200);
    const payload = (await goodLogin.json()) as {ok: boolean; token: string};
    assert.equal(payload.ok, true);

    // Exhaust auth-write rate limiter (> 20 attempts in window)
    let hit429 = false;
    for (let i = 0; i < 22; i += 1) {
      const r = await fetch(`${baseUrl}/api/auth/login`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({passcode: 'wrong'}),
      });
      if (r.status === 429) {
        hit429 = true;
        assert.ok(r.headers.get('retry-after'));
        break;
      }
    }
    assert.equal(hit429, true);
  });
});

test('BridgeAuthManager rejects expired session tokens', () => {
  const mgr = new BridgeAuthManager({
    rootDir: os.tmpdir(),
    env: {ZERO_BRIDGE_TOKEN: 'expired-check-token', ZERO_SESSION_SECRET: 'unit-test-secret'},
  });
  const expired = mgr.issueSessionToken(-1000);
  assert.equal(mgr.verifySessionToken(expired.token), null);
});
