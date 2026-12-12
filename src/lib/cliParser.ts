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

export const ALLOWED_TOP_COMMANDS = new Set([
  'init',
  'status',
  'doctor',
  'help',
  'logs',
  'config',
  'ai',
  'ollama',
  'agent',
  'agents',
  'memory',
  'echo',
  'project',
  'world',
  'factory',
  'evolution',
  'director',
  'shorts',
  'music',
  'learn',
  'arch',
  'providers',
  'quality',
]);

const FORBIDDEN_CHARS_RE = /[;|&`$><\n\r\\]/;
const INLINE_SECRET_FLAG_RE = /^--(?:token|secret|password|api-key)=?/i;

/**
 * Tokenizes a CLI command string respecting single and double quotes,
 * while strictly blocking shell metacharacters, path traversal, and non-allowlisted commands.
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
    if (INLINE_SECRET_FLAG_RE.test(token)) {
      return {
        ok: false,
        error: 'Do not pass inline tokens/secrets on the command line; use ZERO_OLLAMA_REMOTE_TOKEN or --token-env.',
      };
    }
  }

  // Allow optional --json flag before subcommand
  const firstNonFlag = tokens[0] === '--json' ? tokens[1] : tokens[0];
  if (!firstNonFlag || !ALLOWED_TOP_COMMANDS.has(firstNonFlag)) {
    return {
      ok: false,
      error: `Unsupported command "${firstNonFlag ?? ''}". Allowed: ${Array.from(ALLOWED_TOP_COMMANDS).join(', ')}.`,
    };
  }

  return {
    ok: true,
    args: tokens,
    displayCommand: `zero ${tokens.join(' ')}`,
  };
}
