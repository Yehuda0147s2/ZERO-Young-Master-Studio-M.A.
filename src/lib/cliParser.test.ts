import test from 'node:test';
import assert from 'node:assert/strict';
import {parseSafeZeroCommand} from './cliParser';

test('parses simple and quoted zero CLI commands', () => {
  const res = parseSafeZeroCommand('zero project create "AI Education" --objective "Hebrew AI video"');
  assert.equal(res.ok, true);
  if (res.ok) {
    assert.deepEqual(res.args, [
      'project',
      'create',
      'AI Education',
      '--objective',
      'Hebrew AI video',
    ]);
  }
});

test('accepts commands without leading zero prefix', () => {
  const res = parseSafeZeroCommand('agents list');
  assert.equal(res.ok, true);
  if (res.ok) {
    assert.deepEqual(res.args, ['agents', 'list']);
  }
});

test('blocks shell metacharacters and command chaining', () => {
  for (const bad of ['status; ls', 'status | cat', 'echo $(id)', 'status && rm -rf /']) {
    const res = parseSafeZeroCommand(bad);
    assert.equal(res.ok, false, `Expected failure for ${bad}`);
  }
});

test('blocks path traversal and unknown commands', () => {
  assert.equal(parseSafeZeroCommand('project show ../../secret').ok, false);
  assert.equal(parseSafeZeroCommand('bash -c id').ok, false);
});

test('rejects unclosed quotes', () => {
  assert.equal(parseSafeZeroCommand('project create "unclosed').ok, false);
});

test('allows Phase 3 ai, agent, and memory CLI commands', () => {
  const cases = [
    ['zero ai status', ['ai', 'status']],
    ['zero ai models inspect local-q4', ['ai', 'models', 'inspect', 'local-q4']],
    ['zero ai infer local-q4 "Explain your role in ZERO"', ['ai', 'infer', 'local-q4', 'Explain your role in ZERO']],
    ['zero agent think NOVA "Research artificial intelligence"', ['agent', 'think', 'NOVA', 'Research artificial intelligence']],
    ['zero agents collaborate PRJ-D250222B', ['agents', 'collaborate', 'PRJ-D250222B']],
    ['zero memory search artificial', ['memory', 'search', 'artificial']],
  ] as const;

  for (const [cmd, expected] of cases) {
    const res = parseSafeZeroCommand(cmd);
    assert.equal(res.ok, true, `Expected ${cmd} to parse`);
    if (res.ok) {
      assert.deepEqual(res.args, [...expected]);
    }
  }
});

test('allows v0.3.0 Dual Ollama and provider CLI commands while blocking inline secrets', () => {
  const cases = [
    ['zero ai providers', ['ai', 'providers']],
    ['zero ai provider status', ['ai', 'provider', 'status']],
    ['zero ai provider set ollama', ['ai', 'provider', 'set', 'ollama']],
    ['zero ollama status', ['ollama', 'status']],
    ['zero ollama local status', ['ollama', 'local', 'status']],
    ['zero ollama remote status', ['ollama', 'remote', 'status']],
    ['zero ollama models --mode remote', ['ollama', 'models', '--mode', 'remote']],
    ['zero ollama chat qwen2.5:3b "Explain ZERO architecture"', ['ollama', 'chat', 'qwen2.5:3b', 'Explain ZERO architecture']],
  ] as const;

  for (const [cmd, expected] of cases) {
    const res = parseSafeZeroCommand(cmd);
    assert.equal(res.ok, true, `Expected ${cmd} to parse`);
    if (res.ok) {
      assert.deepEqual(res.args, [...expected]);
    }
  }

  assert.equal(
    parseSafeZeroCommand('zero ollama remote configure --token secret123').ok,
    false
  );
});

test('allows ZERO 2.0 ecosystem CLI commands', () => {
  const cases = [
    ['zero director produce "Create a Hebrew educational video"', ['director', 'produce', 'Create a Hebrew educational video']],
    ['zero director resume RUN-1234', ['director', 'resume', 'RUN-1234']],
    ['zero shorts generate PRJ-1234 --count 4', ['shorts', 'generate', 'PRJ-1234', '--count', '4']],
    ['zero music compose "AI Pulse" --mood tech_focus', ['music', 'compose', 'AI Pulse', '--mood', 'tech_focus']],
    ['zero learn course "Neural Networks" --difficulty beginner', ['learn', 'course', 'Neural Networks', '--difficulty', 'beginner']],
    ['zero arch demo --name "Civic Pavilion" --floors 3 --cutaway', ['arch', 'demo', '--name', 'Civic Pavilion', '--floors', '3', '--cutaway']],
    ['zero providers catalog --probe', ['providers', 'catalog', '--probe']],
    ['zero quality audit --project PRJ-1234', ['quality', 'audit', '--project', 'PRJ-1234']],
  ] as const;

  for (const [cmd, expected] of cases) {
    const res = parseSafeZeroCommand(cmd);
    assert.equal(res.ok, true, `Expected ${cmd} to parse`);
    if (res.ok) {
      assert.deepEqual(res.args, [...expected]);
    }
  }
});

test('Phase 2 strict subcommand, option, and arity allowlists block invalid syntax', () => {
  const rejected = [
    'zero project delete PRJ-1234',
    'zero ai hack',
    'zero agents destroy NOVA',
    'zero status --exec id',
    'zero project list --shell',
    'zero director run "Test" --unknown-flag foo',
    'zero logs --limit',
    'zero status unexpected_extra_arg',
    'zero arch demo --cutaway=true',
    'zero project show',
    'zero ollama remote configure --remote-token=leak',
    'zero ollama remote configure --auth-secret xyz',
    'zero ollama remote configure --api_key=leak',
    'zero ollama remote configure --prompt-token',
  ];
  for (const bad of rejected) {
    const res = parseSafeZeroCommand(bad);
    assert.equal(res.ok, false, `Expected strict allowlist rejection for: ${bad}`);
  }

  const accepted = [
    ['zero --json logs --limit=10 --level=ERROR', ['--json', 'logs', '--limit=10', '--level=ERROR']],
    ['zero director run "Build course" --style=professional_teacher', ['director', 'run', 'Build course', '--style=professional_teacher']],
    ['zero project search --query "AI" --active-only', ['project', 'search', '--query', 'AI', '--active-only']],
    ['zero ai provider set ollama --fallback llama.cpp', ['ai', 'provider', 'set', 'ollama', '--fallback', 'llama.cpp']],
    ['zero ollama remote configure --token-env ZERO_OLLAMA_REMOTE_TOKEN', ['ollama', 'remote', 'configure', '--token-env', 'ZERO_OLLAMA_REMOTE_TOKEN']],
  ] as const;

  for (const [cmd, expected] of accepted) {
    const res = parseSafeZeroCommand(cmd);
    assert.equal(res.ok, true, `Expected strict allowlist acceptance for: ${cmd}`);
    if (res.ok) {
      assert.deepEqual(res.args, [...expected]);
    }
  }
});

test('Phase 2 typed option rules reject out-of-range numbers, invalid enums, and excessive argument lengths', () => {
  const invalidTyped = [
    'zero arch demo --floors 7',
    'zero arch demo --floors 0',
    'zero arch demo --floors abc',
    'zero arch demo --unit px',
    'zero arch demo --lighting neon',
    'zero shorts generate PRJ-1234 --aspect 16:9',
    'zero shorts generate PRJ-1234 --count 5',
    'zero music compose "Theme" --duration 90',
    'zero learn course "Math" --difficulty extreme',
    'zero logs --limit 9999',
    'zero ai infer local-q4 "hi" --temp 3.5',
    `zero memory search ${'a'.repeat(550)}`,
    'zero director run ' + 'a'.repeat(980),
  ];
  for (const bad of invalidTyped) {
    const res = parseSafeZeroCommand(bad);
    assert.equal(res.ok, false, `Expected typed rule rejection for: ${bad}`);
  }
});
