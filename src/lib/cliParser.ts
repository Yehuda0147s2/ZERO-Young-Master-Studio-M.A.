export interface ParsedCliCommand {
  ok: true;
  args: string[];
  displayCommand: string;
}

export interface RejectedCliCommand {
  ok: false;
  error: string;
}

export type CliParseResult = ParsedCliCommand | RejectedCliCommand;

interface ValueFlagRule {
  kind: 'int' | 'float' | 'enum' | 'string';
  min?: number;
  max?: number;
  maxLen?: number;
  choices?: readonly string[];
}

interface LeafCommandSpec {
  kind: 'leaf';
  minArgs: number;
  maxArgs: number;
  maxPositionalLen?: number;
  valueFlags?: readonly string[];
  flagRules?: Record<string, ValueFlagRule>;
  boolFlags?: readonly string[];
}

interface BranchCommandSpec {
  kind: 'branch';
  subcommands: Record<string, CommandNodeSpec>;
}

type CommandNodeSpec = LeafCommandSpec | BranchCommandSpec;

const SHARED_FLAG_RULES: Record<string, ValueFlagRule> = {
  '--limit': {kind: 'int', min: 1, max: 500},
  '--level': {kind: 'enum', choices: ['INFO', 'WARNING', 'ERROR']},
  '--fallback': {kind: 'enum', choices: ['ollama', 'llama.cpp', 'none']},
  '--ctx': {kind: 'int', min: 256, max: 131072},
  '--max-tokens': {kind: 'int', min: 1, max: 32768},
  '--threads': {kind: 'int', min: 1, max: 128},
  '--timeout': {kind: 'int', min: 1, max: 3600},
  '--temp': {kind: 'float', min: 0, max: 2},
  '--mode': {kind: 'enum', choices: ['local', 'remote']},
  '--selection-mode': {kind: 'enum', choices: ['preferred', 'manual', 'local', 'remote']},
  '--fallback-endpoint': {kind: 'enum', choices: ['local', 'remote', 'none']},
  '--aspect': {kind: 'enum', choices: ['9:16', '1:1']},
  '--count': {kind: 'int', min: 1, max: 4},
  '--mood': {kind: 'enum', choices: ['educational_inspiring', 'tech_focus', 'documentary_calm', 'shorts_energetic']},
  '--duration': {kind: 'float', min: 4, max: 45},
  '--difficulty': {kind: 'enum', choices: ['beginner', 'intermediate', 'advanced']},
  '--lang': {kind: 'enum', choices: ['en', 'he']},
  '--floors': {kind: 'int', min: 1, max: 6},
  '--active-floor': {kind: 'int', min: 1, max: 6},
  '--unit': {kind: 'enum', choices: ['m', 'ft']},
  '--lighting': {kind: 'enum', choices: ['day', 'sunset', 'night']},
  '--material': {
    kind: 'enum',
    choices: ['travertine_stone', 'warm_oak', 'brushed_steel', 'architectural_glass', 'dark_basalt'],
  },
  '--url': {kind: 'string', maxLen: 260},
  '--model': {kind: 'string', maxLen: 160},
  '--embedding-model': {kind: 'string', maxLen: 160},
  '--token-env': {kind: 'string', maxLen: 80},
  '--name': {kind: 'string', maxLen: 120},
  '--title': {kind: 'string', maxLen: 120},
  '--project': {kind: 'string', maxLen: 64},
  '--agent': {kind: 'string', maxLen: 64},
  '--from': {kind: 'string', maxLen: 64},
  '--to': {kind: 'string', maxLen: 64},
  '--content': {kind: 'string', maxLen: 500},
  '--objective': {kind: 'string', maxLen: 500},
  '--system': {kind: 'string', maxLen: 500},
  '--audience': {kind: 'string', maxLen: 200},
  '--summary': {kind: 'string', maxLen: 240},
  '--query': {kind: 'string', maxLen: 160},
  '--tag': {kind: 'string', maxLen: 40},
  '--path': {kind: 'string', maxLen: 200},
  '--resume': {kind: 'string', maxLen: 64},
  '--store-key': {kind: 'string', maxLen: 80},
  '--style': {kind: 'string', maxLen: 64},
  '--template': {kind: 'string', maxLen: 64},
  '--interrupt-after': {kind: 'string', maxLen: 64},
};

const leaf = (
  minArgs: number,
  maxArgs: number,
  opts?: {
    valueFlags?: readonly string[];
    boolFlags?: readonly string[];
    maxPositionalLen?: number;
  }
): LeafCommandSpec => ({
  kind: 'leaf',
  minArgs,
  maxArgs,
  maxPositionalLen: opts?.maxPositionalLen ?? 500,
  valueFlags: opts?.valueFlags,
  boolFlags: opts?.boolFlags,
});

const branch = (subcommands: Record<string, CommandNodeSpec>): BranchCommandSpec => ({
  kind: 'branch',
  subcommands,
});

const CLI_ALLOWLIST_TREE: Record<string, CommandNodeSpec> = {
  init: leaf(0, 0),
  status: leaf(0, 0),
  doctor: leaf(0, 0),
  help: leaf(0, 0),
  logs: leaf(0, 0, {valueFlags: ['--limit', '--level']}),
  config: branch({
    show: leaf(0, 0),
  }),
  ai: branch({
    status: leaf(0, 0),
    providers: leaf(0, 0),
    provider: branch({
      status: leaf(0, 0),
      set: leaf(1, 1, {valueFlags: ['--fallback']}),
    }),
    models: branch({
      list: leaf(0, 0),
      inspect: leaf(1, 1),
      register: leaf(1, 1, {valueFlags: ['--name', '--ctx']}),
      test: leaf(1, 1),
      load: leaf(1, 1),
      unload: leaf(0, 1),
    }),
    infer: leaf(2, 2, {
      valueFlags: ['--system', '--max-tokens', '--ctx', '--threads', '--timeout', '--temp'],
    }),
  }),
  ollama: branch({
    status: leaf(0, 0),
    local: branch({
      status: leaf(0, 0),
    }),
    remote: branch({
      status: leaf(0, 0),
      configure: leaf(0, 0, {
        valueFlags: [
          '--url',
          '--model',
          '--embedding-model',
          '--timeout',
          '--token-env',
          '--selection-mode',
          '--fallback-endpoint',
        ],
        boolFlags: [
          '--verify-tls',
          '--no-verify-tls',
          '--clear-token',
          '--allow-insecure-http',
          '--allow-public-remote',
          '--fallback-enabled',
        ],
      }),
    }),
    models: leaf(0, 0, {valueFlags: ['--mode']}),
    running: leaf(0, 0, {valueFlags: ['--mode']}),
    inspect: leaf(1, 1, {valueFlags: ['--mode']}),
    pull: leaf(1, 1, {valueFlags: ['--mode'], boolFlags: ['--yes']}),
    test: leaf(1, 1, {valueFlags: ['--mode']}),
    chat: leaf(2, 2, {
      valueFlags: ['--mode', '--system', '--max-tokens'],
      boolFlags: ['--stream', '--json-format'],
    }),
    embeddings: leaf(2, 2, {valueFlags: ['--mode', '--store-key']}),
  }),
  agents: branch({
    list: leaf(0, 0),
    status: leaf(0, 0),
    run: leaf(1, 1, {valueFlags: ['--objective']}),
    collaborate: leaf(1, 1, {valueFlags: ['--resume']}),
    workforce: leaf(0, 0),
  }),
  agent: branch({
    think: leaf(2, 2, {valueFlags: ['--project']}),
    execute: leaf(2, 2),
  }),
  memory: branch({
    inspect: leaf(0, 0),
    search: leaf(1, 1, {valueFlags: ['--limit']}),
  }),
  echo: branch({
    status: leaf(0, 0),
    history: leaf(0, 0, {valueFlags: ['--project', '--agent', '--limit']}),
    send: leaf(0, 0, {valueFlags: ['--from', '--to', '--content', '--project']}),
  }),
  project: branch({
    create: leaf(1, 1, {valueFlags: ['--objective']}),
    list: leaf(0, 0),
    show: leaf(1, 1),
    run: leaf(1, 1),
    search: leaf(0, 0, {valueFlags: ['--query', '--tag'], boolFlags: ['--active-only']}),
    tag: leaf(2, 2),
    duplicate: leaf(1, 1, {valueFlags: ['--title']}),
    archive: leaf(1, 1),
    unarchive: leaf(1, 1),
    version: leaf(1, 1, {valueFlags: ['--summary']}),
    backup: leaf(1, 1, {valueFlags: ['--path']}),
    restore: leaf(1, 1),
  }),
  world: branch({
    status: leaf(0, 0),
    characters: leaf(0, 0),
    export: leaf(0, 0, {valueFlags: ['--name']}),
    templates: leaf(0, 0),
    'export-template': leaf(1, 1, {valueFlags: ['--name']}),
    assets: leaf(0, 0, {valueFlags: ['--project']}),
  }),
  factory: branch({
    research: leaf(1, 1),
    video: leaf(1, 1),
  }),
  director: branch({
    run: leaf(1, 1, {valueFlags: ['--project', '--style', '--template', '--interrupt-after']}),
    produce: leaf(1, 1, {valueFlags: ['--project', '--style', '--template', '--interrupt-after']}),
    resume: leaf(1, 1, {valueFlags: ['--interrupt-after']}),
    list: leaf(0, 0, {valueFlags: ['--limit']}),
    show: leaf(1, 1),
    modify: leaf(3, 3, {maxPositionalLen: 900}),
  }),
  shorts: branch({
    generate: leaf(1, 1, {valueFlags: ['--aspect', '--count']}),
  }),
  music: branch({
    compose: leaf(1, 1, {valueFlags: ['--project', '--mood', '--duration']}),
    analyze: leaf(1, 1),
  }),
  learn: branch({
    course: leaf(1, 1, {valueFlags: ['--audience', '--difficulty', '--lang', '--project']}),
    list: leaf(0, 0),
  }),
  arch: branch({
    demo: leaf(0, 0, {
      valueFlags: ['--name', '--floors', '--unit', '--lighting', '--active-floor', '--material', '--project'],
      boolFlags: ['--cutaway'],
    }),
  }),
  providers: branch({
    catalog: leaf(0, 0, {boolFlags: ['--probe']}),
  }),
  quality: branch({
    audit: leaf(0, 0, {valueFlags: ['--project']}),
    repair: leaf(1, 1),
    list: leaf(0, 0),
  }),
  evolution: branch({
    inspect: leaf(0, 0),
    test: leaf(0, 0),
  }),
};

export const ALLOWED_TOP_COMMANDS = new Set(Object.keys(CLI_ALLOWLIST_TREE));

const FORBIDDEN_CHARS_RE = /[;|&`$><\n\r\\\0]/;
const INLINE_SECRET_FLAG_RE = /^--(?:[a-z0-9_-]*[-_])?(?:token|secret|password|api[-_]?key)(?:=|$)/i;
const SAFE_SECRET_REF_FLAGS = new Set(['--token-env', '--clear-token']);

function validateFlagValue(commandPath: string, flagName: string, rawVal: string, rule?: ValueFlagRule): string | null {
  if (!rawVal.length) {
    return `Flag "${flagName}" for "zero ${commandPath}" requires a non-empty value.`;
  }
  const maxLen = rule?.maxLen ?? 500;
  if (rawVal.length > maxLen) {
    return `Value for "${flagName}" exceeds maximum length of ${maxLen} characters.`;
  }
  if (!rule) return null;
  if (rule.kind === 'int') {
    if (!/^-?\d+$/.test(rawVal)) {
      return `Flag "${flagName}" for "zero ${commandPath}" expects an integer, received "${rawVal}".`;
    }
    const parsed = Number(rawVal);
    if ((rule.min !== undefined && parsed < rule.min) || (rule.max !== undefined && parsed > rule.max)) {
      return `Flag "${flagName}" must be between ${rule.min} and ${rule.max} (received ${parsed}).`;
    }
  } else if (rule.kind === 'float') {
    if (!/^-?\d+(?:\.\d+)?$/.test(rawVal)) {
      return `Flag "${flagName}" for "zero ${commandPath}" expects a numeric value, received "${rawVal}".`;
    }
    const parsed = Number(rawVal);
    if ((rule.min !== undefined && parsed < rule.min) || (rule.max !== undefined && parsed > rule.max)) {
      return `Flag "${flagName}" must be between ${rule.min} and ${rule.max} (received ${parsed}).`;
    }
  } else if (rule.kind === 'enum' && rule.choices && !rule.choices.includes(rawVal)) {
    return `Unsupported value "${rawVal}" for "${flagName}". Allowed: ${rule.choices.join(', ')}.`;
  }
  return null;
}

function validateLeafArgs(
  commandPath: string,
  spec: LeafCommandSpec,
  restTokens: string[]
): string | null {
  const allowedValueFlags = new Set(spec.valueFlags ?? []);
  const allowedBoolFlags = new Set(spec.boolFlags ?? []);
  const positional: string[] = [];
  const maxPosLen = spec.maxPositionalLen ?? 500;

  for (let i = 0; i < restTokens.length; i += 1) {
    const tok = restTokens[i];
    if (tok.startsWith('-')) {
      const eqIdx = tok.indexOf('=');
      const flagName = eqIdx >= 0 ? tok.slice(0, eqIdx) : tok;
      const inlineVal = eqIdx >= 0 ? tok.slice(eqIdx + 1) : null;

      if (allowedBoolFlags.has(flagName)) {
        if (inlineVal !== null) {
          return `Flag "${flagName}" for "${commandPath}" does not take a value.`;
        }
        continue;
      }
      if (allowedValueFlags.has(flagName)) {
        const rule = spec.flagRules?.[flagName] ?? SHARED_FLAG_RULES[flagName];
        if (inlineVal !== null) {
          const valErr = validateFlagValue(commandPath, flagName, inlineVal, rule);
          if (valErr) return valErr;
          continue;
        }
        if (i + 1 >= restTokens.length) {
          return `Flag "${flagName}" for "${commandPath}" requires a value.`;
        }
        const nextVal = restTokens[i + 1];
        const valErr = validateFlagValue(commandPath, flagName, nextVal, rule);
        if (valErr) return valErr;
        i += 1;
        continue;
      }
      return `Unsupported option "${flagName}" for "zero ${commandPath}".`;
    }
    if (tok.length > maxPosLen) {
      return `Argument for "zero ${commandPath}" exceeds maximum length of ${maxPosLen} characters.`;
    }
    positional.push(tok);
  }

  if (positional.length < spec.minArgs || positional.length > spec.maxArgs) {
    if (spec.minArgs === spec.maxArgs) {
      return `"zero ${commandPath}" expects exactly ${spec.minArgs} argument(s), received ${positional.length}.`;
    }
    return `"zero ${commandPath}" expects between ${spec.minArgs} and ${spec.maxArgs} argument(s), received ${positional.length}.`;
  }

  return null;
}

/**
 * Tokenizes a CLI command string respecting single and double quotes,
 * while strictly blocking shell metacharacters, path traversal, inline secrets,
 * non-allowlisted subcommands, and non-allowlisted flags.
 */
export function parseSafeZeroCommand(rawInput: string): CliParseResult {
  if (typeof rawInput !== 'string') {
    return {ok: false, error: 'Command must be a string.'};
  }
  const trimmed = rawInput.trim();
  if (!trimmed) {
    return {ok: false, error: 'Enter a zero CLI command (e.g. status, agents list, doctor).'};
  }
  if (trimmed.length > 1000) {
    return {ok: false, error: 'Command exceeds maximum length of 1000 characters.'};
  }
  if (FORBIDDEN_CHARS_RE.test(trimmed)) {
    return {
      ok: false,
      error: 'Shell metacharacters (;, |, &, `, $, >, <) are blocked for security.',
    };
  }

  const tokens: string[] = [];
  let current = '';
  let quote: '"' | "'" | null = null;

  for (let i = 0; i < trimmed.length; i += 1) {
    const ch = trimmed[i];
    if (quote) {
      if (ch === quote) {
        quote = null;
      } else {
        current += ch;
      }
      continue;
    }
    if (ch === '"' || ch === "'") {
      quote = ch;
      continue;
    }
    if (/\s/.test(ch)) {
      if (current.length > 0) {
        tokens.push(current);
        current = '';
      }
      continue;
    }
    current += ch;
  }

  if (quote !== null) {
    return {ok: false, error: 'Unclosed quote in command input.'};
  }
  if (current.length > 0) {
    tokens.push(current);
  }
  if (tokens.length === 0) {
    return {ok: false, error: 'Empty command.'};
  }

  // Strip optional leading "zero" or "./zero"
  if (tokens[0] === 'zero' || tokens[0] === './zero') {
    tokens.shift();
  }
  if (tokens.length === 0) {
    return {ok: true, args: ['help'], displayCommand: 'zero help'};
  }

  for (const token of tokens) {
    if (token.includes('..') || token.includes('\0')) {
      return {ok: false, error: 'Path traversal sequences are not allowed.'};
    }
    const flagPart = token.split('=')[0] ?? token;
    if (INLINE_SECRET_FLAG_RE.test(token) && !SAFE_SECRET_REF_FLAGS.has(flagPart)) {
      return {
        ok: false,
        error: 'Do not pass inline tokens/secrets on the command line; use ZERO_OLLAMA_REMOTE_TOKEN or --token-env.',
      };
    }
  }

  let cursor = 0;
  if (tokens[cursor] === '--json') {
    cursor += 1;
  }

  const topCmd = tokens[cursor];
  if (!topCmd || !ALLOWED_TOP_COMMANDS.has(topCmd)) {
    return {
      ok: false,
      error: `Unsupported command "${topCmd ?? ''}". Allowed: ${Array.from(ALLOWED_TOP_COMMANDS).join(', ')}.`,
    };
  }

  let node: CommandNodeSpec = CLI_ALLOWLIST_TREE[topCmd];
  const resolvedPath = [topCmd];
  cursor += 1;

  while (node.kind === 'branch') {
    const subTok = tokens[cursor];
    if (!subTok) {
      return {
        ok: false,
        error: `Command "zero ${resolvedPath.join(' ')}" requires a subcommand (${Object.keys(node.subcommands).join(', ')}).`,
      };
    }
    const nextNode = node.subcommands[subTok];
    if (!nextNode) {
      return {
        ok: false,
        error: `Unsupported subcommand "${subTok}" for "zero ${resolvedPath.join(' ')}". Allowed: ${Object.keys(node.subcommands).join(', ')}.`,
      };
    }
    resolvedPath.push(subTok);
    node = nextNode;
    cursor += 1;
  }

  const argError = validateLeafArgs(resolvedPath.join(' '), node, tokens.slice(cursor));
  if (argError) {
    return {ok: false, error: argError};
  }

  return {
    ok: true,
    args: tokens,
    displayCommand: `zero ${tokens.join(' ')}`,
  };
}
