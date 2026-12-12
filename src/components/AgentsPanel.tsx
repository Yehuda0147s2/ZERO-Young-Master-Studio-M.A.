import React, {useState} from 'react';
import {Cpu, Play} from 'lucide-react';
import type {AgentRecord, EchoMessageRecord, SpecialistAgentRecord, WorkforceSummary} from '../types';
import {EchoPanel} from './EchoPanel';

interface AgentsPanelProps {
  agents: AgentRecord[];
  workforce?: WorkforceSummary;
  echoStatus: {
    status: string;
    total_messages: number;
    queued: number;
    delivered: number;
    acknowledged: number;
    failed: number;
    registered_subscribers: string[];
  } | null;
  messages: EchoMessageRecord[];
  busy: boolean;
  onRunAgent: (agentId: string) => Promise<void>;
  onSendEcho: (sender: string, receiver: string, content: string) => Promise<void>;
}

export function AgentsPanel({
  agents,
  workforce,
  echoStatus,
  messages,
  busy,
  onRunAgent,
  onSendEcho,
}: AgentsPanelProps) {
  const [section, setSection] = useState<'workforce' | 'echo'>('workforce');
  const [expandedSpecId, setExpandedSpecId] = useState<string | null>(null);
  const specialists: SpecialistAgentRecord[] = workforce?.specialist_agents ?? [];

  return (
    <section className="space-y-5" aria-label="25-Agent Digital Workforce and ECHO Bus">
      <div className="border border-slate-800 bg-slate-900/80 px-5 py-3.5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Cpu className="w-4 h-4 text-amber-400" aria-hidden="true" />
          <div>
            <div className="text-sm font-semibold text-slate-100">
              ZERO 2.0 Autonomous Workforce ({workforce?.total_workforce ?? agents.length + specialists.length} Agents)
            </div>
            <div className="text-xs text-slate-400 font-mono">
              Device Profile: {workforce?.device_profile ?? 'DESKTOP'} · {workforce?.profile_policy ?? 'bounded_parallel'} · Workers:{' '}
              {workforce?.safe_concurrent_workers ?? 1}
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setSection('workforce')}
            className={`px-3 py-1.5 text-xs font-mono border ${
              section === 'workforce'
                ? 'bg-amber-500 text-slate-950 border-amber-400 font-semibold'
                : 'bg-slate-950 text-slate-300 border-slate-700 hover:border-amber-400'
            }`}
          >
            Core ({agents.length}) + Specialists ({specialists.length})
          </button>
          <button
            type="button"
            onClick={() => setSection('echo')}
            className={`px-3 py-1.5 text-xs font-mono border ${
              section === 'echo'
                ? 'bg-amber-500 text-slate-950 border-amber-400 font-semibold'
                : 'bg-slate-950 text-slate-300 border-slate-700 hover:border-amber-400'
            }`}
          >
            ECHO Bus ({echoStatus?.total_messages ?? messages.length})
          </button>
        </div>
      </div>

      {section === 'echo' ? (
        <EchoPanel
          echoStatus={echoStatus}
          messages={messages}
          agents={agents}
          busy={busy}
          onSendMessage={onSendEcho}
        />
      ) : (
        <div className="space-y-6">
          {/* Core 10 Agents */}
          <div className="border border-slate-800 bg-slate-900/80">
            <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 border-b border-slate-800">
              <h2 className="text-sm font-semibold text-slate-100">Core Studio Directors (10)</h2>
              <span className="text-xs font-mono text-slate-400 tabular-nums">{agents.length} core registered</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-xs text-slate-400 bg-slate-950/40">
                    <th className="py-2.5 px-4 font-medium">Agent</th>
                    <th className="py-2.5 px-4 font-medium">Role &amp; Room</th>
                    <th className="py-2.5 px-4 font-medium">Behavior State</th>
                    <th className="py-2.5 px-4 font-medium">Health</th>
                    <th className="py-2.5 px-4 font-medium text-right">Workload</th>
                    <th className="py-2.5 px-4 font-medium text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {agents.map((agent) => (
                    <tr key={agent.agent_id} className="hover:bg-slate-800/40 transition-colors">
                      <td className="py-2.5 px-4 font-mono font-semibold text-amber-400 whitespace-nowrap">
                        {agent.agent_id}
                      </td>
                      <td className="py-2.5 px-4">
                        <div className="font-medium text-slate-100 text-xs">{agent.role}</div>
                        <div className="text-[11px] text-slate-400">{agent.workspace_room}</div>
                      </td>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-200 whitespace-nowrap">
                        {agent.behavior_state}
                      </td>
                      <td className="py-2.5 px-4 font-mono text-xs whitespace-nowrap">
                        <span className={agent.health_status === 'HEALTHY' ? 'text-emerald-400' : 'text-red-400'}>
                          {agent.health_status}
                        </span>
                      </td>
                      <td className="py-2.5 px-4 font-mono text-xs text-slate-300 text-right tabular-nums">
                        {agent.current_workload}
                      </td>
                      <td className="py-2.5 px-4 text-right whitespace-nowrap">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void onRunAgent(agent.agent_id)}
                          aria-label={`Run ${agent.agent_id}`}
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 text-xs font-medium text-slate-100 bg-slate-800 border border-slate-700 hover:border-amber-400 hover:text-amber-300 disabled:opacity-50 transition-colors"
                        >
                          <Play className="w-3 h-3" aria-hidden="true" />
                          Run {agent.agent_id}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* 15 ZERO 2.0 Specialist Agents */}
          <div className="border border-slate-800 bg-slate-900/80">
            <div className="flex flex-wrap items-center justify-between gap-4 px-5 py-3.5 border-b border-slate-800">
              <div>
                <h2 className="text-sm font-semibold text-slate-100">ZERO 2.0 Specialist Workforce (15)</h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Schema-validated specialists with explicit permissions, timeout/retry limits, and SQLite execution metrics.
                </p>
              </div>
              <span className="text-xs font-mono text-slate-400 tabular-nums">{specialists.length} specialists</span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400 bg-slate-950/40">
                    <th className="py-2.5 px-4 font-medium">Specialist ID</th>
                    <th className="py-2.5 px-4 font-medium">Department &amp; Role</th>
                    <th className="py-2.5 px-4 font-medium">Parent</th>
                    <th className="py-2.5 px-4 font-medium">Limits</th>
                    <th className="py-2.5 px-4 font-medium text-right">Runs / Avg ms</th>
                    <th className="py-2.5 px-4 font-medium text-right">Contracts</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {specialists.map((sp) => {
                    const isOpen = expandedSpecId === sp.agent_id;
                    return (
                      <React.Fragment key={sp.agent_id}>
                        <tr className="hover:bg-slate-800/40 transition-colors">
                          <td className="py-2.5 px-4 font-mono font-semibold text-amber-300 whitespace-nowrap">
                            {sp.agent_id}
                          </td>
                          <td className="py-2.5 px-4">
                            <div className="font-medium text-slate-100">{sp.role}</div>
                            <div className="text-[11px] text-slate-400">{sp.department}</div>
                          </td>
                          <td className="py-2.5 px-4 font-mono text-slate-300">{sp.parent_agent_id}</td>
                          <td className="py-2.5 px-4 font-mono text-slate-400 tabular-nums whitespace-nowrap">
                            {sp.execution_limits.max_tokens} tok · {sp.execution_limits.timeout_seconds}s · {sp.execution_limits.max_retries} retries
                          </td>
                          <td className="py-2.5 px-4 font-mono text-right text-slate-200 tabular-nums whitespace-nowrap">
                            {sp.metrics.runs_count} ({sp.metrics.avg_duration_ms} ms)
                          </td>
                          <td className="py-2.5 px-4 text-right whitespace-nowrap">
                            <button
                              type="button"
                              onClick={() => setExpandedSpecId(isOpen ? null : sp.agent_id)}
                              className="px-2 py-1 font-mono border border-slate-700 bg-slate-950 text-slate-200 hover:border-amber-400"
                            >
                              {isOpen ? 'Hide' : 'Schemas'}
                            </button>
                          </td>
                        </tr>
                        {isOpen && (
                          <tr className="bg-slate-950/90">
                            <td colSpan={6} className="px-4 py-3 font-mono text-[11px] text-slate-300 space-y-1.5">
                              <div>
                                <span className="text-amber-400">System Prompt:</span> {sp.system_instructions}
                              </div>
                              <div>
                                <span className="text-emerald-400">Permissions:</span> {sp.permissions.join(', ')} ·{' '}
                                <span className="text-amber-400">Tools:</span> {sp.tools.join(', ')}
                              </div>
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-2 pt-1">
                                <div className="border border-slate-800 p-2">
                                  Input Schema: {JSON.stringify(sp.input_schema)}
                                </div>
                                <div className="border border-slate-800 p-2">
                                  Output Schema: {JSON.stringify(sp.output_schema)}
                                </div>
                              </div>
                            </td>
                          </tr>
                        )}
                      </React.Fragment>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
