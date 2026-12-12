import React, {useState} from 'react';
import {Lock, ShieldCheck} from 'lucide-react';

interface AuthGateProps {
  setupRequired: boolean;
  envConfigured: boolean;
  onAuthenticated: (token: string) => void;
}

export function AuthGate({setupRequired, envConfigured, onAuthenticated}: AuthGateProps) {
  const [passcode, setPasscode] = useState('');
  const [confirmPasscode, setConfirmPasscode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!passcode.trim()) {
      setError('Enter a studio passcode.');
      return;
    }
    if (setupRequired) {
      if (passcode.length < 6) {
        setError('Passcode must be at least 6 characters.');
        return;
      }
      if (passcode !== confirmPasscode) {
        setError('Passcodes do not match.');
        return;
      }
    }

    setSubmitting(true);
    setError(null);
    try {
      const endpoint = setupRequired ? '/api/auth/setup' : '/api/auth/login';
      const res = await fetch(endpoint, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        credentials: 'same-origin',
        body: JSON.stringify({passcode}),
      });
      const payload = (await res.json()) as {ok?: boolean; token?: string; error?: string};
      if (!res.ok || !payload.ok || !payload.token) {
        setError(payload.error ?? `Authentication failed (HTTP ${res.status}).`);
        return;
      }
      onAuthenticated(payload.token);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to reach ZERO bridge.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex items-center justify-center px-4">
      <div className="w-full max-w-md border border-slate-800 bg-slate-900/90 p-6 space-y-5">
        <div className="flex items-start gap-3">
          <div className="p-2 bg-amber-500/10 border border-amber-500/40 text-amber-400">
            {setupRequired ? (
              <ShieldCheck className="w-5 h-5" aria-hidden="true" />
            ) : (
              <Lock className="w-5 h-5" aria-hidden="true" />
            )}
          </div>
          <div>
            <h1 className="text-base font-bold text-slate-50 tracking-tight">
              ZERO — YOUNG MASTER STUDIO
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              {setupRequired
                ? 'First-run security setup: create the local studio passcode to unlock the bridge.'
                : envConfigured
                  ? 'Enter the configured ZERO bridge passcode to unlock Command Center.'
                  : 'Enter your studio passcode to unlock Command Center.'}
            </p>
          </div>
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
          <div>
            <label htmlFor="studio-passcode" className="block text-xs font-medium text-slate-300 mb-1.5">
              {setupRequired ? 'Create Studio Passcode (min 6 characters)' : 'Studio Passcode'}
            </label>
            <input
              id="studio-passcode"
              type="password"
              autoComplete={setupRequired ? 'new-password' : 'current-password'}
              value={passcode}
              onChange={(e) => setPasscode(e.target.value)}
              placeholder="Enter passcode"
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>

          {setupRequired && (
            <div>
              <label
                htmlFor="studio-passcode-confirm"
                className="block text-xs font-medium text-slate-300 mb-1.5"
              >
                Confirm Studio Passcode
              </label>
              <input
                id="studio-passcode-confirm"
                type="password"
                autoComplete="new-password"
                value={confirmPasscode}
                onChange={(e) => setConfirmPasscode(e.target.value)}
                placeholder="Confirm passcode"
                className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
              />
            </div>
          )}

          {error && (
            <div role="alert" className="border border-red-800 bg-red-950/50 px-3 py-2 text-xs text-red-200">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 px-4 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors"
          >
            {submitting
              ? 'Verifying...'
              : setupRequired
                ? 'Set Passcode & Unlock Studio'
                : 'Unlock ZERO Studio'}
          </button>
        </form>
      </div>
    </div>
  );
}
