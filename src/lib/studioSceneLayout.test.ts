import assert from 'node:assert/strict';
import test from 'node:test';
import {buildEchoArcSpecs, getCameraPreset, resolveStudioRooms} from './studioSceneLayout.ts';
import type {AgentRecord, EchoMessageRecord} from '../types.ts';

test('resolveStudioRooms synthesizes 10 stations in a circular studio ring', () => {
  const sampleAgents: AgentRecord[] = [
    {
      agent_id: 'ZERO',
      name: 'ZERO',
      role: 'Executive Director',
      personality: 'Decisive',
      capabilities: [],
      tools: [],
      permissions: [],
      health_status: 'HEALTHY',
      behavior_state: 'WORKING',
      current_workload: 1,
      active_task_id: null,
      workspace_room: 'ZERO Command Center',
      updated_at: '2026-01-01T00:00:00Z',
    },
  ];
  const rooms = resolveStudioRooms(undefined, sampleAgents);
  assert.equal(rooms.length, 10);
  const zero = rooms.find((r) => r.agent_id === 'ZERO');
  assert.ok(zero);
  assert.equal(zero.behavior_state, 'WORKING');
  assert.equal(zero.current_workload, 1);
  // Radial distance from center is ~9.5m
  const dist = Math.hypot(zero.position[0], zero.position[2]);
  assert.ok(Math.abs(dist - 9.5) < 0.01);
});

test('getCameraPreset frames Young Master and focused studio rooms cleanly', () => {
  const rooms = resolveStudioRooms(undefined, []);
  const ym = getCameraPreset('young_master', null);
  assert.deepEqual(ym.target, [0, 1.55, 0]);

  const atlas = rooms.find((r) => r.agent_id === 'ATLAS')!;
  const focused = getCameraPreset('focus_room', atlas);
  assert.deepEqual(focused.target, [atlas.position[0], 1.15, atlas.position[2]]);
  const camDist = Math.hypot(focused.position[0] - atlas.position[0], focused.position[2] - atlas.position[2]);
  assert.ok(camDist > 3.0);
});

test('buildEchoArcSpecs deduplicates routes and elevates spline midpoint', () => {
  const rooms = resolveStudioRooms(undefined, []);
  const msgs: EchoMessageRecord[] = [
    {
      message_id: 'M1',
      sender: 'ZERO',
      receiver: 'NOVA',
      project_id: 'P1',
      message_type: 'TASK_ASSIGNMENT',
      content: 'Start research',
      attachments: [],
      timestamp: '2026-01-01T00:00:00Z',
      status: 'DELIVERED',
      priority: 1,
    },
    {
      message_id: 'M2',
      sender: 'ZERO',
      receiver: 'NOVA',
      project_id: 'P1',
      message_type: 'AGENT_REQUEST',
      content: 'Duplicate route',
      attachments: [],
      timestamp: '2026-01-01T00:00:01Z',
      status: 'DELIVERED',
      priority: 1,
    },
    {
      message_id: 'M3',
      sender: 'ZERO',
      receiver: 'ALL',
      project_id: 'P1',
      message_type: 'BROADCAST',
      content: 'Broadcast skipped from point-to-point arcs',
      attachments: [],
      timestamp: '2026-01-01T00:00:02Z',
      status: 'DELIVERED',
      priority: 1,
    },
  ];
  const arcs = buildEchoArcSpecs(msgs, rooms);
  assert.equal(arcs.length, 1);
  assert.equal(arcs[0].fromAgent, 'ZERO');
  assert.equal(arcs[0].toAgent, 'NOVA');
  assert.ok(arcs[0].midPos[1] > 2.2);
});
