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


