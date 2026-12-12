import React, {useState} from 'react';
import {Send} from 'lucide-react';
import type {AgentRecord, EchoMessageRecord, StudioSnapshot} from '../types';

interface EchoPanelProps {
  echoStatus: StudioSnapshot['echoStatus'] | null;
  messages: EchoMessageRecord[];
  agents: AgentRecord[];
  busy: boolean;
  onSendMessage: (sender: string, receiver: string, content: string) => Promise<void>;
}

export function EchoPanel({
  echoStatus,
  messages,
  agents,
  busy,
  onSendMessage,
}: EchoPanelProps) {
  const [sender, setSender] = useState('ZERO');
  const [receiver, setReceiver] = useState('NOVA');
  const [content, setContent] = useState('');
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!content.trim()) {
      setError('Message content cannot be empty.');
      return;
    }
    setError(null);
    await onSendMessage(sender, receiver, content.trim());
    setContent('');
  };

  return (
    <section className="space-y-6" aria-label="ECHO Communication Bus">
      <div className="border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-slate-100">
              ECHO Multi-Agent Communication Bus
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Status: {echoStatus?.status ?? 'UNKNOWN'} · Delivered: {echoStatus?.delivered ?? 0} · Queued: {echoStatus?.queued ?? 0} · Failed: {echoStatus?.failed ?? 0}
            </p>
          </div>
          <span className="text-xs font-mono text-slate-300 tabular-nums">
            {echoStatus?.total_messages ?? 0} total messages
          </span>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
          <div className="md:col-span-2">
            <label htmlFor="echo-sender" className="block text-xs font-medium text-slate-300 mb-1.5">
              From
            </label>
            <select
              id="echo-sender"
              value={sender}
              onChange={(e) => setSender(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 font-mono focus:border-amber-400 focus:outline-none"
            >
              {agents.map((a) => (
                <option key={a.agent_id} value={a.agent_id}>
                  {a.agent_id}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-2">
            <label htmlFor="echo-receiver" className="block text-xs font-medium text-slate-300 mb-1.5">
              To
            </label>
            <select
              id="echo-receiver"
              value={receiver}
              onChange={(e) => setReceiver(e.target.value)}
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 font-mono focus:border-amber-400 focus:outline-none"
            >
              <option value="ALL">ALL (Broadcast)</option>
              {agents.map((a) => (
                <option key={a.agent_id} value={a.agent_id}>
                  {a.agent_id}
                </option>
              ))}
            </select>
          </div>
          <div className="md:col-span-6">
            <label htmlFor="echo-content" className="block text-xs font-medium text-slate-300 mb-1.5">
              Message Content
            </label>
            <input
              id="echo-content"
              type="text"
              value={content}
              onChange={(e) => setContent(e.target.value)}
              placeholder="Verify source references for upcoming AI script."
              className="w-full px-3 py-2 text-sm bg-slate-950 border border-slate-700 text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
          </div>
          <div className="md:col-span-2">
            <button
              type="submit"
              disabled={busy}
              className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 text-sm font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50 transition-colors whitespace-nowrap shrink-0"
            >
              <Send className="w-3.5 h-3.5" aria-hidden="true" />
              Send Message
            </button>
          </div>
        </form>
        {error && (
          <p role="alert" className="mt-2 text-xs text-red-400">
            {error}
          </p>
        )}
      </div>

      <div className="border border-slate-800 bg-slate-900/80">
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-100">Persistent Message History</h3>
          <span className="text-xs font-mono text-slate-400 tabular-nums">
            Showing {messages.length} latest
          </span>
        </div>

        {messages.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-400">
            No ECHO messages recorded yet. Send a message above or run a project pipeline.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                  <th className="py-2.5 px-4 font-medium">Route</th>
                  <th className="py-2.5 px-4 font-medium">Type</th>
                  <th className="py-2.5 px-4 font-medium">Project</th>
                  <th className="py-2.5 px-4 font-medium">Content</th>
                  <th className="py-2.5 px-4 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {messages.map((m) => (
                  <tr key={m.message_id} className="hover:bg-slate-800/40">
                    <td className="py-2.5 px-4 font-mono text-amber-400 whitespace-nowrap">
                      {m.sender} → {m.receiver}
                    </td>
                    <td className="py-2.5 px-4 font-mono text-slate-300 whitespace-nowrap">
                      {m.message_type}
                    </td>
                    <td className="py-2.5 px-4 font-mono text-slate-400 whitespace-nowrap">
                      {m.project_id ?? '—'}
                    </td>
                    <td className="py-2.5 px-4 text-slate-200 max-w-md">{m.content}</td>
                    <td className="py-2.5 px-4 font-mono text-emerald-400 whitespace-nowrap">
                      {m.status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
