import type {AgentRecord, EchoMessageRecord, WorldRoomSpec} from '../types';

export type CameraPresetId = 'overview' | 'young_master' | 'command_ring' | 'focus_room';

export interface CameraTargetSpec {
  position: [number, number, number];
  target: [number, number, number];
}

export interface EchoArcSpec {
  id: string;
  fromAgent: string;
  toAgent: string;
  fromPos: [number, number, number];
  midPos: [number, number, number];
  toPos: [number, number, number];
  colorHex: string;
}

const DEFAULT_ROOMS: Array<{
  agent_id: string;
  room: string;
  wing: string;
  angle_deg: number;
  color_hex: string;
}> = [
  {agent_id: 'ZERO', room: 'ZERO Command Center', wing: 'Command', angle_deg: 0, color_hex: '#F59E0B'},
  {agent_id: 'ECHO', room: 'ECHO Communication Center', wing: 'Comms', angle_deg: 36, color_hex: '#38BDF8'},
  {agent_id: 'NOVA', room: 'NOVA Research Lab', wing: 'Research', angle_deg: 72, color_hex: '#818CF8'},
  {agent_id: 'PIXEL', room: 'PIXEL Creative Studio', wing: 'Design', angle_deg: 108, color_hex: '#F472B6'},
  {agent_id: 'ATLAS', room: 'ATLAS Architecture Studio', wing: '3D World', angle_deg: 144, color_hex: '#34D399'},
  {agent_id: 'MOTION', room: 'MOTION Animation Stage', wing: 'Motion', angle_deg: 180, color_hex: '#FB923C'},
  {agent_id: 'VOX', room: 'VOX Audio Studio', wing: 'Audio', angle_deg: 216, color_hex: '#A78BFA'},
  {agent_id: 'EDITOR', room: 'EDITOR Production Room', wing: 'Editorial', angle_deg: 252, color_hex: '#2DD4BF'},
  {agent_id: 'SENTINEL', room: 'SENTINEL Quality Lab', wing: 'QA', angle_deg: 288, color_hex: '#F87171'},
  {agent_id: 'PUBLISHER', room: 'PUBLISHER Distribution Center', wing: 'Distribution', angle_deg: 324, color_hex: '#60A5FA'},
];

export const BEHAVIOR_STATE_COLORS: Record<string, string> = {
  IDLE: '#64748B',
  WORKING: '#F59E0B',
  SPEAKING: '#38BDF8',
  WAITING: '#A78BFA',
  COMPLETED: '#10B981',
  ERROR: '#EF4444',
};

export function resolveStudioRooms(
  worldRooms: WorldRoomSpec[] | undefined,
  agents: AgentRecord[]
): WorldRoomSpec[] {
  if (worldRooms && worldRooms.length > 0) {
    return worldRooms;
  }
  const byId = new Map(agents.map((a) => [a.agent_id.toUpperCase(), a]));
  const radius = 9.5;
  return DEFAULT_ROOMS.map((spec) => {
    const rad = (spec.angle_deg * Math.PI) / 180;
    const x = Number((Math.sin(rad) * radius).toFixed(3));
    const z = Number((-Math.cos(rad) * radius).toFixed(3));
    const row = byId.get(spec.agent_id);
    return {
      agent_id: spec.agent_id,
      room: row?.workspace_room || spec.room,
      wing: spec.wing,
      behavior_state: row?.behavior_state || 'IDLE',
      health_status: row?.health_status || 'HEALTHY',
      current_workload: row?.current_workload ?? 0,
      angle_deg: spec.angle_deg,
      color_hex: spec.color_hex,
      position: [x, 0, z],
      facing_yaw_rad: Number(Math.atan2(-x, -z).toFixed(4)),
    };
  });
}

export function getCameraPreset(
  preset: CameraPresetId,
  focusedRoom: WorldRoomSpec | null
): CameraTargetSpec {
  if (preset === 'young_master') {
    return {
      position: [2.6, 2.55, 4.4],
      target: [0, 1.55, 0],
    };
  }
  if (preset === 'command_ring') {
    return {
      position: [0, 21.5, 8.5],
      target: [0, 0.3, 0],
    };
  }
  if (preset === 'focus_room' && focusedRoom) {
    const [rx, , rz] = focusedRoom.position;
    const norm = Math.hypot(rx, rz) || 1;
    const ux = rx / norm;
    const uz = rz / norm;
    return {
      position: [Number((rx - ux * 4.2 + uz * 1.4).toFixed(3)), 3.1, Number((rz - uz * 4.2 - ux * 1.4).toFixed(3))],
      target: [rx, 1.15, rz],
    };
  }
  return {
    position: [14.5, 11.8, 16.5],
    target: [0, -0.45, 0.9],
  };
}

export function buildEchoArcSpecs(
  messages: EchoMessageRecord[],
  rooms: WorldRoomSpec[],
  maxArcs = 8
): EchoArcSpec[] {
  const posByAgent = new Map(rooms.map((r) => [r.agent_id, r.position]));
  const colorByAgent = new Map(rooms.map((r) => [r.agent_id, r.color_hex]));
  const seenRoutes = new Set<string>();
  const arcs: EchoArcSpec[] = [];

  for (const msg of messages) {
    const from = msg.sender.toUpperCase();
    const to = msg.receiver.toUpperCase();
    if (to === 'ALL' || from === to) continue;
    const fromPos = posByAgent.get(from);
    const toPos = posByAgent.get(to);
    if (!fromPos || !toPos) continue;
    const routeKey = `${from}->${to}`;
    if (seenRoutes.has(routeKey)) continue;
    seenRoutes.add(routeKey);

    const dist = Math.hypot(toPos[0] - fromPos[0], toPos[2] - fromPos[2]);
    const midY = Number((2.2 + Math.min(3.5, dist * 0.16)).toFixed(3));
    arcs.push({
      id: msg.message_id,
      fromAgent: from,
      toAgent: to,
      fromPos: [fromPos[0], 1.55, fromPos[2]],
      midPos: [
        Number(((fromPos[0] + toPos[0]) * 0.5).toFixed(3)),
        midY,
        Number(((fromPos[2] + toPos[2]) * 0.5).toFixed(3)),
      ],
      toPos: [toPos[0], 1.55, toPos[2]],
      colorHex: colorByAgent.get(from) || '#F59E0B',
    });
    if (arcs.length >= maxArcs) break;
  }
  return arcs;
}
