import {useEffect, useMemo, useRef, useState} from 'react';
import * as THREE from 'three';
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js';
import {RoomEnvironment} from 'three/examples/jsm/environments/RoomEnvironment.js';
import {Building2, Download, Eye, EyeOff, Layers, Pause, Play, Sparkles} from 'lucide-react';
import {
  BEHAVIOR_STATE_COLORS,
  buildEchoArcSpecs,
  getCameraPreset,
  resolveStudioRooms,
  type CameraPresetId,
} from '../lib/studioSceneLayout';
import {
  TEMPLATE_SCENE_SPECS,
  VALID_RIG_CLIPS,
  YOUNG_MASTER_STYLES,
  convertMetersToUnit,
  getArchitectureLightingPalette,
  resolveSafeRigClip,
  type ValidRigClip,
} from '../lib/studioV2Helpers';
import type {
  AgentRecord,
  ArchitectureSpec,
  CliRunEntry,
  EchoMessageRecord,
  SceneTemplateSpec,
  VisualAssetRecord,
  WorldRoomSpec,
  YoungMasterSpec,
} from '../types';

type ViewportMode = 'hq' | 'templates' | 'architecture';

interface Studio3DViewportProps {
  agents: AgentRecord[];
  messages: EchoMessageRecord[];
  worldRooms?: WorldRoomSpec[];
  youngMaster?: YoungMasterSpec;
  sceneTemplates?: SceneTemplateSpec[];
  assetRegistry?: VisualAssetRecord[];
  busy: boolean;
  onRunAgent: (agentId: string) => Promise<void>;
  onExportGltf: () => Promise<string | null>;
  onExecuteCli?: (command: string) => Promise<CliRunEntry | null>;
}

const SOFTWARE_GL_RE = /SwiftShader|llvmpipe|Softpipe/i;

function detectSoftwareGl(): boolean {
  try {
    const probe = document.createElement('canvas');
    const gl = probe.getContext('webgl2') || probe.getContext('webgl');
    if (!gl) return false;
    const dbg = gl.getExtension('WEBGL_debug_renderer_info');
    if (!dbg) return false;
    const renderer = String(gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) || '');
    return SOFTWARE_GL_RE.test(renderer);
  } catch {
    return false;
  }
}

function buildYoungMasterRig(): {
  root: THREE.Group;
  leftArm: THREE.Group;
  rightArm: THREE.Group;
  headGroup: THREE.Group;
} {
  const root = new THREE.Group();
  root.name = 'YOUNG_MASTER';

  const sneakerMat = new THREE.MeshStandardMaterial({color: '#e2e8f0', roughness: 0.45, metalness: 0.05});
  const trouserMat = new THREE.MeshStandardMaterial({color: '#1e293b', roughness: 0.8, metalness: 0.05});
  const shirtMat = new THREE.MeshStandardMaterial({color: '#090d16', roughness: 0.85, metalness: 0.02});
  const jacketMat = new THREE.MeshStandardMaterial({color: '#1d4ed8', roughness: 0.5, metalness: 0.12});
  const goldMat = new THREE.MeshStandardMaterial({color: '#eab308', roughness: 0.25, metalness: 0.85});
  const skinMat = new THREE.MeshStandardMaterial({color: '#d49a73', roughness: 0.65, metalness: 0.0});
  const hairMat = new THREE.MeshStandardMaterial({color: '#0f172a', roughness: 0.9, metalness: 0.02});
  const glassesMat = new THREE.MeshStandardMaterial({color: '#020617', roughness: 0.25, metalness: 0.8});

  const shoeGeo = new THREE.BoxGeometry(0.14, 0.09, 0.26);
  const legGeo = new THREE.CylinderGeometry(0.085, 0.075, 0.78, 12);
  for (const side of [-1, 1]) {
    const shoe = new THREE.Mesh(shoeGeo, sneakerMat);
    shoe.position.set(side * 0.12, 0.045, 0.04);
    shoe.userData = {selectableId: 'YOUNG_MASTER'};
    root.add(shoe);

    const leg = new THREE.Mesh(legGeo, trouserMat);
    leg.position.set(side * 0.12, 0.47, 0);
    leg.userData = {selectableId: 'YOUNG_MASTER'};
    root.add(leg);
  }

  const shirt = new THREE.Mesh(new THREE.BoxGeometry(0.38, 0.6, 0.2), shirtMat);
  shirt.position.set(0, 1.15, 0.01);
  shirt.userData = {selectableId: 'YOUNG_MASTER'};
  root.add(shirt);

  const jacketBody = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.64, 0.24), jacketMat);
  jacketBody.position.set(0, 1.16, -0.02);
  jacketBody.userData = {selectableId: 'YOUNG_MASTER'};
  root.add(jacketBody);

  const lapelGeo = new THREE.BoxGeometry(0.06, 0.52, 0.03);
  for (const side of [-1, 1]) {
    const lapel = new THREE.Mesh(lapelGeo, goldMat);
    lapel.position.set(side * 0.13, 1.18, 0.105);
    lapel.rotation.z = side * -0.08;
    lapel.userData = {selectableId: 'YOUNG_MASTER'};
    root.add(lapel);
  }

  const buildArm = (side: -1 | 1) => {
    const arm = new THREE.Group();
    arm.position.set(side * 0.29, 1.42, 0);
    const sleeve = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.055, 0.46, 10), jacketMat);
    sleeve.position.set(0, -0.21, 0);
    sleeve.userData = {selectableId: 'YOUNG_MASTER'};
    arm.add(sleeve);

    const cuff = new THREE.Mesh(new THREE.CylinderGeometry(0.058, 0.058, 0.05, 10), goldMat);
    cuff.position.set(0, -0.44, 0);
    cuff.userData = {selectableId: 'YOUNG_MASTER'};
    arm.add(cuff);

    const hand = new THREE.Mesh(new THREE.SphereGeometry(0.055, 10, 10), skinMat);
    hand.position.set(0, -0.5, 0.02);
    hand.userData = {selectableId: 'YOUNG_MASTER'};
    arm.add(hand);
    return arm;
  };
  const leftArm = buildArm(-1);
  const rightArm = buildArm(1);
  root.add(leftArm, rightArm);

  const headGroup = new THREE.Group();
  headGroup.position.set(0, 1.63, 0);

  const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.065, 0.07, 0.12, 10), skinMat);
  neck.position.set(0, -0.1, 0);
  neck.userData = {selectableId: 'YOUNG_MASTER'};
  headGroup.add(neck);

  const cranium = new THREE.Mesh(new THREE.SphereGeometry(0.155, 16, 16), skinMat);
  cranium.scale.set(0.95, 1.08, 0.98);
  cranium.userData = {selectableId: 'YOUNG_MASTER'};
  headGroup.add(cranium);

  const curlOffsets: Array<[number, number, number, number]> = [
    [0, 0.13, -0.02, 0.135],
    [-0.08, 0.11, 0.02, 0.085],
    [0.08, 0.11, 0.02, 0.085],
    [-0.05, 0.12, -0.08, 0.095],
    [0.05, 0.12, -0.08, 0.095],
  ];
  for (const [hx, hy, hz, r] of curlOffsets) {
    const curl = new THREE.Mesh(new THREE.SphereGeometry(r, 10, 10), hairMat);
    curl.position.set(hx, hy, hz);
    curl.userData = {selectableId: 'YOUNG_MASTER'};
    headGroup.add(curl);
  }

  const rimGeo = new THREE.TorusGeometry(0.042, 0.008, 8, 16);
  for (const side of [-1, 1]) {
    const rim = new THREE.Mesh(rimGeo, glassesMat);
    rim.position.set(side * 0.055, 0.02, 0.142);
    rim.userData = {selectableId: 'YOUNG_MASTER'};
    headGroup.add(rim);
  }
  const bridge = new THREE.Mesh(new THREE.BoxGeometry(0.036, 0.01, 0.012), glassesMat);
  bridge.position.set(0, 0.025, 0.145);
  bridge.userData = {selectableId: 'YOUNG_MASTER'};
  headGroup.add(bridge);

  const goatee = new THREE.Mesh(new THREE.ConeGeometry(0.038, 0.07, 10), hairMat);
  goatee.rotation.x = Math.PI;
  goatee.position.set(0, -0.1, 0.125);
  goatee.userData = {selectableId: 'YOUNG_MASTER'};
  headGroup.add(goatee);

  root.add(headGroup);
  return {root, leftArm, rightArm, headGroup};
}

function buildAgentPod(room: WorldRoomSpec): {
  pod: THREE.Group;
  beaconMat: THREE.MeshStandardMaterial;
  ringMat: THREE.MeshStandardMaterial;
  avatarHead: THREE.Mesh;
} {
  const pod = new THREE.Group();
  pod.position.set(room.position[0], 0, room.position[2]);
  pod.rotation.y = room.facing_yaw_rad;

  const stateColor = BEHAVIOR_STATE_COLORS[room.behavior_state] || '#64748b';
  const baseMat = new THREE.MeshStandardMaterial({color: '#1e293b', roughness: 0.55, metalness: 0.35});
  const deskMat = new THREE.MeshStandardMaterial({color: '#0f172a', roughness: 0.35, metalness: 0.55});
  const beaconMat = new THREE.MeshStandardMaterial({
    color: room.color_hex,
    emissive: room.color_hex,
    emissiveIntensity: room.behavior_state === 'IDLE' ? 0.25 : 0.7,
    roughness: 0.3,
    metalness: 0.4,
  });
  const ringMat = new THREE.MeshStandardMaterial({
    color: stateColor,
    emissive: stateColor,
    emissiveIntensity: room.behavior_state === 'IDLE' ? 0.2 : 0.75,
    roughness: 0.3,
    metalness: 0.7,
  });

  const plinth = new THREE.Mesh(new THREE.CylinderGeometry(1.75, 1.95, 0.22, 8), baseMat);
  plinth.position.y = 0.11;
  plinth.receiveShadow = true;
  plinth.userData = {selectableId: room.agent_id};
  pod.add(plinth);

  const ring = new THREE.Mesh(new THREE.TorusGeometry(1.72, 0.045, 8, 24), ringMat);
  ring.rotation.x = Math.PI / 2;
  ring.position.y = 0.23;
  ring.userData = {selectableId: room.agent_id};
  pod.add(ring);

  const desk = new THREE.Mesh(new THREE.BoxGeometry(2.05, 0.72, 0.72), deskMat);
  desk.position.set(0, 0.58, 0.48);
  desk.castShadow = true;
  desk.receiveShadow = true;
  desk.userData = {selectableId: room.agent_id};
  pod.add(desk);

  const screen = new THREE.Mesh(new THREE.BoxGeometry(1.45, 0.58, 0.06), beaconMat);
  screen.position.set(0, 1.24, 0.42);
  screen.rotation.x = -0.14;
  screen.userData = {selectableId: room.agent_id};
  pod.add(screen);

  const bodyMat = new THREE.MeshStandardMaterial({color: '#334155', roughness: 0.45, metalness: 0.45});
  const torso = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.18, 0.62, 12), bodyMat);
  torso.position.set(0, 0.86, -0.42);
  torso.castShadow = true;
  torso.userData = {selectableId: room.agent_id};
  pod.add(torso);

  const shoulders = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.14, 0.22), bodyMat);
  shoulders.position.set(0, 1.12, -0.42);
  shoulders.userData = {selectableId: room.agent_id};
  pod.add(shoulders);

  const avatarHead = new THREE.Mesh(new THREE.SphereGeometry(0.16, 14, 14), bodyMat);
  avatarHead.position.set(0, 1.38, -0.42);
  avatarHead.userData = {selectableId: room.agent_id};
  pod.add(avatarHead);

  const visor = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.075, 0.1), beaconMat);
  visor.position.set(0, 0.02, 0.12);
  visor.userData = {selectableId: room.agent_id};
  avatarHead.add(visor);

  return {pod, beaconMat, ringMat, avatarHead};
}

function disposeGroupChildren(group: THREE.Group) {
  while (group.children.length > 0) {
    const child = group.children[0];
    group.remove(child);
    child.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        obj.geometry.dispose();
        if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
        else if (obj.material) obj.material.dispose();
      }
    });
  }
}

function populateHqGroup(
  hqGroup: THREE.Group,
  rooms: WorldRoomSpec[],
  echoArcs: ReturnType<typeof buildEchoArcSpecs>
): {
  podRefs: Array<{room: WorldRoomSpec; avatarHead: THREE.Mesh}>;
  arcPulses: Array<{mesh: THREE.Mesh; curve: THREE.QuadraticBezierCurve3; phase: number}>;
} {
  const podRefs: Array<{room: WorldRoomSpec; avatarHead: THREE.Mesh}> = [];
  for (const room of rooms) {
    const built = buildAgentPod(room);
    hqGroup.add(built.pod);
    podRefs.push({room, avatarHead: built.avatarHead});
  }

  const arcPulses: Array<{mesh: THREE.Mesh; curve: THREE.QuadraticBezierCurve3; phase: number}> = [];
  echoArcs.forEach((arc, idx) => {
    const curve = new THREE.QuadraticBezierCurve3(
      new THREE.Vector3(...arc.fromPos),
      new THREE.Vector3(...arc.midPos),
      new THREE.Vector3(...arc.toPos)
    );
    const tubeGeo = new THREE.TubeGeometry(curve, 24, 0.03, 6, false);
    const tubeMat = new THREE.MeshStandardMaterial({
      color: arc.colorHex,
      emissive: arc.colorHex,
      emissiveIntensity: 0.65,
      roughness: 0.3,
      metalness: 0.2,
    });
    hqGroup.add(new THREE.Mesh(tubeGeo, tubeMat));

    const pulseMesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.11, 10, 10),
      new THREE.MeshStandardMaterial({color: '#f8fafc', emissive: arc.colorHex, emissiveIntensity: 1.0})
    );
    hqGroup.add(pulseMesh);
    arcPulses.push({mesh: pulseMesh, curve, phase: idx * 0.23});
  });

  return {podRefs, arcPulses};
}

export function Studio3DViewport({
  agents,
  messages,
  worldRooms,
  youngMaster,
  sceneTemplates = [],
  assetRegistry = [],
  busy,
  onRunAgent,
  onExportGltf,
  onExecuteCli,
}: Studio3DViewportProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const rooms = useMemo(() => resolveStudioRooms(worldRooms, agents), [worldRooms, agents]);
  const echoArcs = useMemo(() => buildEchoArcSpecs(messages, rooms), [messages, rooms]);

  const [viewportMode, setViewportMode] = useState<ViewportMode>('hq');
  const [preset, setPreset] = useState<CameraPresetId>('overview');
  const [selectedId, setSelectedId] = useState<string>('YOUNG_MASTER');
  const [ymStyle, setYmStyle] = useState<string>('professional_teacher');
  const [ymClip, setYmClip] = useState<ValidRigClip>('explain_gesture_loop');
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('classroom');

  // Architecture Studio Pro state
  const [archName, setArchName] = useState('Civic Learning Pavilion');
  const [archFloors, setArchFloors] = useState<number>(3);
  const [archActiveFloor, setArchActiveFloor] = useState<number | null>(null);
  const [archCutaway, setArchCutaway] = useState<boolean>(true);
  const [archUnit, setArchUnit] = useState<'m' | 'ft'>('m');
  const [archLighting, setArchLighting] = useState<'day' | 'sunset' | 'night'>('day');
  const [archMaterial, setArchMaterial] = useState('travertine_stone');
  const [archSpec, setArchSpec] = useState<ArchitectureSpec | null>(null);

  const [showInspectorDrawer, setShowInspectorDrawer] = useState(false);
  const [playing, setPlaying] = useState<boolean>(true);
  const [hudHidden, setHudHidden] = useState<boolean>(false);
  const [exportNote, setExportNote] = useState<string | null>(null);
  const [webglError, setWebglError] = useState<string | null>(null);

  const playingRef = useRef(playing);
  playingRef.current = playing;
  const clipRef = useRef<ValidRigClip>(ymClip);
  clipRef.current = ymClip;
  const modeRef = useRef<ViewportMode>(viewportMode);
  modeRef.current = viewportMode;
  const roomsRef = useRef(rooms);
  roomsRef.current = rooms;
  const echoArcsRef = useRef(echoArcs);
  echoArcsRef.current = echoArcs;
  const podRefsRef = useRef<Array<{room: WorldRoomSpec; avatarHead: THREE.Mesh}>>([]);
  const arcPulsesRef = useRef<Array<{mesh: THREE.Mesh; curve: THREE.QuadraticBezierCurve3; phase: number}>>([]);

  const camTargetRef = useRef(getCameraPreset('overview', null));
  const animatingCameraRef = useRef(false);
  const requestRenderRef = useRef<(() => void) | null>(null);

  const sceneObjectsRef = useRef<{
    scene: THREE.Scene;
    floorMat: THREE.MeshStandardMaterial;
    keyLight: THREE.DirectionalLight;
    fillLight: THREE.DirectionalLight;
    hqGroup: THREE.Group;
    templateGroup: THREE.Group;
    archGroup: THREE.Group;
  } | null>(null);

  const focusedRoom = useMemo(() => rooms.find((r) => r.agent_id === selectedId) ?? null, [rooms, selectedId]);
  const selectedAgentRecord = useMemo(() => agents.find((a) => a.agent_id === selectedId) ?? null, [agents, selectedId]);

  const applyPreset = (nextPreset: CameraPresetId, targetRoom: WorldRoomSpec | null = focusedRoom) => {
    setPreset(nextPreset);
    camTargetRef.current = getCameraPreset(nextPreset, targetRoom);
    animatingCameraRef.current = true;
    requestRenderRef.current?.();
  };

  const flyCameraTo = (position: [number, number, number], target: [number, number, number]) => {
    camTargetRef.current = {position, target};
    animatingCameraRef.current = true;
    requestRenderRef.current?.();
  };

  useEffect(() => {
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.target instanceof HTMLInputElement || ev.target instanceof HTMLTextAreaElement || ev.target instanceof HTMLSelectElement) return;
      if (ev.key === 'h' || ev.key === 'H') {
        setHudHidden((v) => !v);
      } else if (ev.key === ' ') {
        ev.preventDefault();
        setPlaying((p) => !p);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, []);

  useEffect(() => {
    requestRenderRef.current?.();
  }, [playing]);

  // Mount Three.js WebGL context and persistent scene groups once
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const width = Math.max(320, container.clientWidth);
    const height = Math.max(360, container.clientHeight);
    const isSoftwareGl = detectSoftwareGl();

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({
        antialias: !isSoftwareGl,
        powerPreference: isSoftwareGl ? 'low-power' : 'high-performance',
      });
    } catch (err) {
      setWebglError(err instanceof Error ? err.message : 'WebGL context could not be initialized.');
      return;
    }

    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, isSoftwareGl ? 1.5 : 2));
    renderer.setSize(width, height, false);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.05;
    renderer.shadowMap.enabled = !isSoftwareGl;
    if (!isSoftwareGl) {
      renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    }

    renderer.domElement.style.display = 'block';
    renderer.domElement.style.width = '100%';
    renderer.domElement.style.height = '100%';
    container.innerHTML = '';
    container.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#091122');
    scene.fog = new THREE.Fog('#091122', 26, 68);

    const pmrem = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envRT = pmrem.fromScene(roomEnv, 0.04);
    scene.environment = envRT.texture;
    roomEnv.dispose();
    pmrem.dispose();

    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 140);
    const initialCam = camTargetRef.current;
    camera.position.set(...initialCam.position);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.08;
    controls.minDistance = 2.6;
    controls.maxDistance = 42;
    controls.maxPolarAngle = Math.PI * 0.48;
    controls.target.set(...initialCam.target);
    controls.update();

    const hemi = new THREE.HemisphereLight('#c7d2fe', '#0f172a', 0.7);
    scene.add(hemi);

    const keyLight = new THREE.DirectionalLight('#fffbeb', 1.9);
    keyLight.position.set(10, 16, 11);
    if (!isSoftwareGl) {
      keyLight.castShadow = true;
      keyLight.shadow.mapSize.set(1024, 1024);
      keyLight.shadow.camera.near = 1;
      keyLight.shadow.camera.far = 45;
      keyLight.shadow.camera.left = -16;
      keyLight.shadow.camera.right = 16;
      keyLight.shadow.camera.top = 16;
      keyLight.shadow.camera.bottom = -16;
    }
    scene.add(keyLight);

    const fillLight = new THREE.DirectionalLight('#93c5fd', 0.85);
    fillLight.position.set(-12, 8, -9);
    scene.add(fillLight);

    const floorMat = new THREE.MeshStandardMaterial({color: '#111b2e', roughness: 0.65, metalness: 0.2});
    const floor = new THREE.Mesh(new THREE.CylinderGeometry(18, 18, 0.25, 48), floorMat);
    floor.position.y = -0.125;
    floor.receiveShadow = true;
    scene.add(floor);

    const gridHelper = new THREE.GridHelper(34, 34, '#334155', '#1e293b');
    gridHelper.position.y = 0.01;
    scene.add(gridHelper);

    // Young Master rig stays mounted across HQ & Template modes
    const stageMat = new THREE.MeshStandardMaterial({color: '#1e293b', roughness: 0.35, metalness: 0.45});
    const podium = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.7, 0.36, 32), stageMat);
    podium.position.y = 0.18;
    podium.receiveShadow = true;
    podium.userData = {selectableId: 'YOUNG_MASTER'};

    const podiumTrimMat = new THREE.MeshStandardMaterial({
      color: '#eab308',
      emissive: '#854d0e',
      emissiveIntensity: 0.35,
      roughness: 0.25,
      metalness: 0.85,
    });
    const podiumTrim = new THREE.Mesh(new THREE.TorusGeometry(2.42, 0.05, 10, 48), podiumTrimMat);
    podiumTrim.rotation.x = Math.PI / 2;
    podiumTrim.position.y = 0.36;

    const ymRig = buildYoungMasterRig();
    ymRig.root.position.set(0, 0.36, 0);
    scene.add(podium, podiumTrim, ymRig.root);

    // Group 1: HQ Workstation Pods & ECHO Arcs
    const hqGroup = new THREE.Group();
    hqGroup.visible = modeRef.current === 'hq';
    scene.add(hqGroup);

    const initialHq = populateHqGroup(hqGroup, roomsRef.current, echoArcsRef.current);
    podRefsRef.current = initialHq.podRefs;
    arcPulsesRef.current = initialHq.arcPulses;

    // Group 2: 10 Scene Templates Group
    const templateGroup = new THREE.Group();
    templateGroup.visible = modeRef.current === 'templates';
    scene.add(templateGroup);

    // Group 3: Architecture Studio Pro Group
    const archGroup = new THREE.Group();
    archGroup.visible = modeRef.current === 'architecture';
    scene.add(archGroup);

    sceneObjectsRef.current = {
      scene,
      floorMat,
      keyLight,
      fillLight,
      hqGroup,
      templateGroup,
      archGroup,
    };

    const raycaster = new THREE.Raycaster();
    const pointerNdc = new THREE.Vector2();
    let downX = 0;
    let downY = 0;
    const onPointerDown = (e: PointerEvent) => {
      downX = e.clientX;
      downY = e.clientY;
    };
    const onPointerUp = (e: PointerEvent) => {
      if (Math.hypot(e.clientX - downX, e.clientY - downY) > 5) return;
      const rect = renderer.domElement.getBoundingClientRect();
      pointerNdc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      pointerNdc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(pointerNdc, camera);
      const hits = raycaster.intersectObjects(scene.children, true);
      for (const hit of hits) {
        const sid = hit.object.userData?.selectableId as string | undefined;
        if (sid) {
          setSelectedId(sid);
          if (sid === 'YOUNG_MASTER') {
            setPreset('young_master');
            camTargetRef.current = getCameraPreset('young_master', null);
            animatingCameraRef.current = true;
            requestRenderRef.current?.();
          } else {
            const match = roomsRef.current.find((r) => r.agent_id === sid) ?? null;
            if (match) {
              setPreset('focus_room');
              camTargetRef.current = getCameraPreset('focus_room', match);
              animatingCameraRef.current = true;
              requestRenderRef.current?.();
            }
          }
          break;
        }
      }
    };
    renderer.domElement.addEventListener('pointerdown', onPointerDown);
    renderer.domElement.addEventListener('pointerup', onPointerUp);

    let disposed = false;
    let needsRender = true;
    let rafId = 0;
    let timeoutId = 0;
    let lastTime = performance.now();
    let elapsedSim = 0;
    const glCtx = renderer.getContext();

    const afterDraw = (onReady: () => void) => {
      if (disposed) return;
      if (isSoftwareGl) {
        if (typeof (glCtx as WebGL2RenderingContext).fenceSync === 'function') {
          const gl2 = glCtx as WebGL2RenderingContext;
          const sync = gl2.fenceSync(gl2.SYNC_GPU_COMMANDS_COMPLETE, 0);
          glCtx.flush();
          if (sync) gl2.deleteSync(sync);
        } else {
          glCtx.finish();
        }
        timeoutId = window.setTimeout(onReady, 420);
      } else {
        rafId = window.requestAnimationFrame(onReady);
      }
    };

    const scheduleTick = () => {
      if (disposed || rafId || timeoutId) return;
      if (isSoftwareGl) timeoutId = window.setTimeout(renderFrame, 60);
      else rafId = window.requestAnimationFrame(renderFrame);
    };

    const requestRender = () => {
      needsRender = true;
      scheduleTick();
    };
    requestRenderRef.current = requestRender;

    const onControlsChange = () => requestRender();
    controls.addEventListener('change', onControlsChange);

    const resizeObserver = new ResizeObserver(() => {
      if (disposed || !container) return;
      const w = Math.max(320, container.clientWidth);
      const h = Math.max(360, container.clientHeight);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h, false);
      requestRender();
    });
    resizeObserver.observe(container);

    const renderFrame = () => {
      rafId = 0;
      timeoutId = 0;
      if (disposed) return;

      const now = performance.now();
      const dt = Math.min(0.1, (now - lastTime) / 1000);
      lastTime = now;

      // Sync podium + Young Master visibility cleanly with viewport mode
      const showYm = modeRef.current !== 'architecture';
      podium.visible = showYm;
      podiumTrim.visible = showYm;
      ymRig.root.visible = showYm;

      if (animatingCameraRef.current) {
        const dest = camTargetRef.current;
        camera.position.x = THREE.MathUtils.damp(camera.position.x, dest.position[0], 5.5, dt);
        camera.position.y = THREE.MathUtils.damp(camera.position.y, dest.position[1], 5.5, dt);
        camera.position.z = THREE.MathUtils.damp(camera.position.z, dest.position[2], 5.5, dt);
        controls.target.x = THREE.MathUtils.damp(controls.target.x, dest.target[0], 5.5, dt);
        controls.target.y = THREE.MathUtils.damp(controls.target.y, dest.target[1], 5.5, dt);
        controls.target.z = THREE.MathUtils.damp(controls.target.z, dest.target[2], 5.5, dt);

        if (
          Math.hypot(
            camera.position.x - dest.position[0],
            camera.position.y - dest.position[1],
            camera.position.z - dest.position[2]
          ) < 0.04
        ) {
          animatingCameraRef.current = false;
        }
        needsRender = true;
      }

      if (playingRef.current) {
        elapsedSim += dt;
        const activeClip = clipRef.current;
        if (activeClip === 'point_visual_right') {
          ymRig.rightArm.rotation.x = -0.85 + Math.sin(elapsedSim * 2.2) * 0.14;
          ymRig.rightArm.rotation.z = -0.35;
          ymRig.leftArm.rotation.x = -0.15;
          ymRig.headGroup.rotation.y = -0.22 + Math.sin(elapsedSim * 1.1) * 0.08;
        } else if (activeClip === 'nod_emphasize') {
          ymRig.rightArm.rotation.x = -0.45 + Math.sin(elapsedSim * 3.0) * 0.22;
          ymRig.leftArm.rotation.x = -0.35 + Math.cos(elapsedSim * 2.5) * 0.15;
          ymRig.headGroup.rotation.x = Math.sin(elapsedSim * 3.2) * 0.14;
          ymRig.headGroup.rotation.y = 0;
        } else if (activeClip === 'turn_to_diagram') {
          ymRig.rightArm.rotation.x = -0.55;
          ymRig.leftArm.rotation.x = -0.25;
          ymRig.headGroup.rotation.y = 0.42 + Math.sin(elapsedSim * 0.8) * 0.08;
          ymRig.headGroup.rotation.x = 0;
        } else if (activeClip === 'idle_breathing') {
          ymRig.rightArm.rotation.x = -0.1 + Math.sin(elapsedSim * 1.1) * 0.04;
          ymRig.leftArm.rotation.x = -0.1 + Math.cos(elapsedSim * 1.1) * 0.04;
          ymRig.headGroup.rotation.y = Math.sin(elapsedSim * 0.6) * 0.08;
          ymRig.headGroup.rotation.x = 0;
        } else {
          // explain_gesture_loop
          ymRig.rightArm.rotation.x = -0.4 + Math.sin(elapsedSim * 2.1) * 0.18;
          ymRig.rightArm.rotation.z = -0.05;
          ymRig.leftArm.rotation.x = -0.2 + Math.cos(elapsedSim * 1.8) * 0.1;
          ymRig.headGroup.rotation.y = Math.sin(elapsedSim * 0.9) * 0.14;
          ymRig.headGroup.rotation.x = 0;
        }

        if (hqGroup.visible) {
          const activePods = podRefsRef.current;
          for (let i = 0; i < activePods.length; i += 1) {
            activePods[i].avatarHead.rotation.y = Math.sin(elapsedSim * 1.2 + i) * 0.18;
          }
          const activePulses = arcPulsesRef.current;
          for (const pulse of activePulses) {
            const t = (elapsedSim * 0.45 + pulse.phase) % 1;
            pulse.curve.getPoint(t, pulse.mesh.position);
          }
        }
        needsRender = true;
      }

      const controlsActive = controls.update();
      if (controlsActive) needsRender = true;

      if (needsRender) {
        needsRender = false;
        renderer.render(scene, camera);
      }

      if (playingRef.current || animatingCameraRef.current || controlsActive) {
        afterDraw(renderFrame);
      }
    };

    renderFrame();

    return () => {
      disposed = true;
      if (rafId) window.cancelAnimationFrame(rafId);
      if (timeoutId) window.clearTimeout(timeoutId);
      resizeObserver.disconnect();
      controls.removeEventListener('change', onControlsChange);
      renderer.domElement.removeEventListener('pointerdown', onPointerDown);
      renderer.domElement.removeEventListener('pointerup', onPointerUp);
      controls.dispose();
      envRT.dispose();
      scene.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry.dispose();
          if (Array.isArray(obj.material)) obj.material.forEach((m) => m.dispose());
          else if (obj.material) obj.material.dispose();
        }
      });
      renderer.dispose();
      sceneObjectsRef.current = null;
      requestRenderRef.current = null;
    };
  }, []);

  // Update HQ agent pods and ECHO arcs in-place without tearing down WebGL or resetting active viewportMode
  useEffect(() => {
    const refs = sceneObjectsRef.current;
    if (!refs) return;
    disposeGroupChildren(refs.hqGroup);
    const rebuilt = populateHqGroup(refs.hqGroup, rooms, echoArcs);
    podRefsRef.current = rebuilt.podRefs;
    arcPulsesRef.current = rebuilt.arcPulses;
    refs.hqGroup.visible = modeRef.current === 'hq';
    requestRenderRef.current?.();
  }, [rooms, echoArcs]);

  // Synchronize 3D mode, active template meshes, architectural floors/cutaway, and lighting presets in-place
  useEffect(() => {
    const refs = sceneObjectsRef.current;
    if (!refs) return;
    const {scene, floorMat, keyLight, fillLight, hqGroup, templateGroup, archGroup} = refs;

    hqGroup.visible = viewportMode === 'hq';
    templateGroup.visible = viewportMode === 'templates';
    archGroup.visible = viewportMode === 'architecture';

    if (viewportMode === 'hq') {
      scene.background = new THREE.Color('#091122');
      scene.fog = new THREE.Fog('#091122', 26, 68);
      floorMat.color.set('#111b2e');
      keyLight.color.set('#fffbeb');
      keyLight.intensity = 1.9;
      fillLight.color.set('#93c5fd');
      fillLight.intensity = 0.85;
    } else if (viewportMode === 'templates') {
      const tpl = TEMPLATE_SCENE_SPECS[selectedTemplateId] ?? TEMPLATE_SCENE_SPECS.classroom;
      scene.background = new THREE.Color(tpl.backdropHex);
      scene.fog = new THREE.Fog(tpl.backdropHex, 26, 68);
      floorMat.color.set(tpl.floorHex);
      keyLight.color.set('#fffbeb');
      keyLight.intensity = 1.95;
      fillLight.color.set(tpl.accentHex);
      fillLight.intensity = 0.8;

      disposeGroupChildren(templateGroup);
      for (const prop of tpl.props) {
        const mesh = new THREE.Mesh(
          new THREE.BoxGeometry(...prop.size),
          new THREE.MeshStandardMaterial({color: prop.color, roughness: 0.45, metalness: 0.25})
        );
        mesh.position.set(...prop.pos);
        mesh.castShadow = true;
        mesh.receiveShadow = true;
        templateGroup.add(mesh);
      }
    } else if (viewportMode === 'architecture') {
      const pal = getArchitectureLightingPalette(archLighting);
      scene.background = new THREE.Color(pal.skyHex);
      scene.fog = new THREE.Fog(pal.skyHex, 32, 84);
      floorMat.color.set(pal.floorHex);
      keyLight.color.set(pal.sunHex);
      keyLight.intensity = pal.sunIntensity;
      fillLight.color.set(pal.ambientHex);
      fillLight.intensity = 0.9;

      disposeGroupChildren(archGroup);
      const w = 14;
      const d = 10;
      const fh = 3.4;
      const matHex =
        archMaterial === 'warm_oak'
          ? '#8B5E3C'
          : archMaterial === 'brushed_steel'
          ? '#94A3B8'
          : archMaterial === 'architectural_glass'
          ? '#7DD3FC'
          : archMaterial === 'dark_basalt'
          ? '#334155'
          : '#D6CFC2';
      const facadeMat = new THREE.MeshStandardMaterial({
        color: matHex,
        roughness: archMaterial === 'architectural_glass' ? 0.2 : 0.65,
        metalness: archMaterial === 'brushed_steel' ? 0.78 : 0.1,
        transparent: archMaterial === 'architectural_glass',
        opacity: archMaterial === 'architectural_glass' ? 0.65 : 1.0,
      });
      const slabMat = new THREE.MeshStandardMaterial({color: '#334155', roughness: 0.7, metalness: 0.2});
      const interiorMat = new THREE.MeshStandardMaterial({
        color: archLighting === 'night' ? '#FBBF24' : '#38BDF8',
        emissive: archLighting === 'night' ? '#D97706' : '#0284C7',
        emissiveIntensity: archLighting === 'night' ? 0.65 : 0.18,
      });

      const visibleLimit = archActiveFloor ?? archFloors;
      for (let i = 0; i < visibleLimit; i += 1) {
        const yb = i * fh;
        const slab = new THREE.Mesh(new THREE.BoxGeometry(w, 0.28, d), slabMat);
        slab.position.set(0, yb + 0.14, 0);
        archGroup.add(slab);

        const isCutFloor = archCutaway && i === visibleLimit - 1;
        const wallH = isCutFloor ? fh * 0.48 : fh - 0.32;
        const backWall = new THREE.Mesh(new THREE.BoxGeometry(w * 0.92, wallH, 0.35), facadeMat);
        backWall.position.set(0, yb + 0.28 + wallH * 0.5, -d * 0.45);
        archGroup.add(backWall);

        const leftWall = new THREE.Mesh(new THREE.BoxGeometry(0.35, wallH, d * 0.9), facadeMat);
        leftWall.position.set(-w * 0.45, yb + 0.28 + wallH * 0.5, 0);
        archGroup.add(leftWall);

        if (!isCutFloor) {
          const frontGlass = new THREE.Mesh(new THREE.BoxGeometry(w * 0.88, wallH * 0.88, 0.14), interiorMat);
          frontGlass.position.set(0, yb + 0.28 + wallH * 0.5, d * 0.44);
          archGroup.add(frontGlass);
        }

        // Interior studio table on each visible floor
        const table = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.75, 1.6), interiorMat);
        table.position.set(0, yb + 0.65, 0);
        archGroup.add(table);
      }

      // Exterior courtyard trees + reflecting pool
      const treeMat = new THREE.MeshStandardMaterial({color: '#15803D', roughness: 0.8});
      for (const sx of [-1, 1]) {
        const tree = new THREE.Mesh(new THREE.ConeGeometry(1.1, 3.2, 10), treeMat);
        tree.position.set(sx * 9.5, 1.6, 5.2);
        archGroup.add(tree);
      }
      const pool = new THREE.Mesh(
        new THREE.BoxGeometry(4.2, 0.08, 5.5),
        new THREE.MeshStandardMaterial({color: '#0EA5E9', roughness: 0.12, metalness: 0.35})
      );
      pool.position.set(10.2, 0.04, -2.5);
      archGroup.add(pool);
    }

    requestRenderRef.current?.();
  }, [viewportMode, selectedTemplateId, archFloors, archActiveFloor, archCutaway, archLighting, archMaterial]);

  const handleStyleSelect = (nextStyle: string) => {
    setYmStyle(nextStyle);
    const match = YOUNG_MASTER_STYLES.find((s) => s.id === nextStyle);
    if (match) {
      const resolved = resolveSafeRigClip(match.clip);
      setYmClip(resolved.clip);
    }
  };

  const handleExportHqGltf = async () => {
    const exportedPath = await onExportGltf();
    if (exportedPath) setExportNote(exportedPath);
  };

  const handleExportTemplateGltf = async () => {
    if (!onExecuteCli) return;
    const entry = await onExecuteCli(`zero --json world export-template ${selectedTemplateId}`);
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as {path?: string};
        if (parsed.path) setExportNote(parsed.path);
      } catch {
        // handled cleanly
      }
    }
  };

  const handleGenerateArchDemo = async () => {
    if (!onExecuteCli) return;
    const safeName = archName.trim().replace(/"/g, "'") || 'Civic Learning Pavilion';
    const cmdParts = [
      `zero --json arch demo --name "${safeName}" --floors ${archFloors} --unit ${archUnit} --lighting ${archLighting} --material ${archMaterial}`,
    ];
    if (archCutaway) cmdParts.push('--cutaway');
    if (archActiveFloor !== null) cmdParts.push(`--active-floor ${archActiveFloor}`);
    const entry = await onExecuteCli(cmdParts.join(' '));
    if (entry?.ok) {
      try {
        const parsed = JSON.parse(entry.stdout) as ArchitectureSpec;
        setArchSpec(parsed);
        if (parsed.gltf_path) setExportNote(parsed.gltf_path);
        setShowInspectorDrawer(true);
      } catch {
        // ignore parse errors
      }
    }
  };

  const activeTemplateObj =
    sceneTemplates.find((t) => t.template_id === selectedTemplateId) ?? sceneTemplates[0] ?? null;

  return (
    <section className="space-y-4" aria-label="Interactive 3D Virtual Studio, Templates, and Architecture Studio Pro">
      <div className="relative w-full h-[68vh] min-h-[480px] max-h-[760px] border border-slate-800 bg-[#091122] overflow-hidden">
        <div ref={containerRef} data-testid="studio-3d-canvas-host" className="w-full h-full" />

        {webglError && (
          <div role="alert" className="absolute inset-0 flex items-center justify-center bg-slate-950 p-6 text-sm text-red-300">
            3D WebGL unavailable in this browser: {webglError}
          </div>
        )}

        {/* Solid opaque top-left controls (zero backdrop-filter over canvas) */}
        <div className="absolute top-3 left-3 right-3 z-10 flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setHudHidden((h) => !h)}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs font-medium bg-slate-900 border border-slate-700 text-slate-200 hover:border-amber-400 transition-colors whitespace-nowrap shrink-0"
            title="Toggle Studio HUD (H)"
          >
            {hudHidden ? <Eye className="w-3.5 h-3.5" aria-hidden="true" /> : <EyeOff className="w-3.5 h-3.5" aria-hidden="true" />}
            {hudHidden ? 'Show Controls' : 'Hide HUD'}
          </button>

          {!hudHidden && (
            <div className="px-3 py-1.5 bg-slate-900 border border-slate-800 text-xs text-slate-300 font-mono truncate min-w-0">
              {viewportMode === 'hq' &&
                (selectedId === 'YOUNG_MASTER'
                  ? `YOUNG_MASTER · ${ymStyle} · clip=${ymClip}`
                  : `${selectedId} · ${selectedAgentRecord?.behavior_state ?? 'IDLE'} · ${selectedAgentRecord?.workspace_room ?? ''}`)}
              {viewportMode === 'templates' &&
                `TEMPLATE: ${activeTemplateObj?.name ?? selectedTemplateId} · ${activeTemplateObj?.category ?? ''} · ${activeTemplateObj?.props_count ?? 3} props`}
              {viewportMode === 'architecture' &&
                `ARCH PRO: ${archName} · ${archFloors}F (${convertMetersToUnit(archFloors * 3.4, archUnit)} tall) · ${archLighting.toUpperCase()}`}
            </div>
          )}
        </div>

        {/* Single collapsible opaque bottom dock */}
        {!hudHidden && (
          <div className="absolute bottom-3 left-3 right-3 z-10 bg-slate-900 border border-slate-700 px-3 py-2.5 flex flex-col gap-2">
            {/* Row 1: Scene Mode Switcher + Playback + Export */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {(
                  [
                    {id: 'hq', label: 'Studio HQ + Young Master 2.0'},
                    {id: 'templates', label: '10 Scene Templates'},
                    {id: 'architecture', label: 'Architecture Studio Pro'},
                  ] as const
                ).map((m) => (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      setViewportMode(m.id);
                      if (m.id === 'architecture') {
                        flyCameraTo([22, 14, 22], [0, archFloors * 1.4, 0]);
                      } else if (m.id === 'templates') {
                        flyCameraTo([9.5, 5.2, 10.8], [0, 1.3, 0]);
                      } else {
                        applyPreset('overview', null);
                      }
                    }}
                    className={`px-2.5 py-1 text-xs font-medium border transition-colors ${
                      viewportMode === m.id
                        ? 'bg-amber-500 text-slate-950 border-amber-400 font-semibold'
                        : 'bg-slate-950 text-slate-300 border-slate-700 hover:border-slate-500'
                    }`}
                  >
                    {m.label}
                  </button>
                ))}
                <button
                  type="button"
                  onClick={() => setPlaying((p) => !p)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-slate-950 text-slate-200 border border-slate-700 hover:border-amber-400"
                >
                  {playing ? <Pause className="w-3 h-3" aria-hidden="true" /> : <Play className="w-3 h-3" aria-hidden="true" />}
                  {playing ? 'Pause' : 'Play'}
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {viewportMode === 'hq' && (
                  <>
                    {selectedId !== 'YOUNG_MASTER' && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void onRunAgent(selectedId)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                      >
                        <Sparkles className="w-3 h-3" aria-hidden="true" />
                        Run {selectedId}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleExportHqGltf()}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-slate-950 text-slate-200 border border-slate-700 hover:border-amber-400 disabled:opacity-50"
                    >
                      <Download className="w-3 h-3" aria-hidden="true" />
                      Export HQ glTF
                    </button>
                  </>
                )}

                {viewportMode === 'templates' && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleExportTemplateGltf()}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                    >
                      <Download className="w-3 h-3" aria-hidden="true" />
                      Export Template glTF
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowInspectorDrawer((s) => !s)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-slate-950 text-slate-200 border border-slate-700 hover:border-amber-400"
                    >
                      <Layers className="w-3 h-3" aria-hidden="true" />
                      Asset Inspector ({assetRegistry.length})
                    </button>
                  </>
                )}

                {viewportMode === 'architecture' && (
                  <>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleGenerateArchDemo()}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-semibold bg-amber-500 text-slate-950 hover:bg-amber-400 disabled:opacity-50"
                    >
                      <Building2 className="w-3 h-3" aria-hidden="true" />
                      Export Arch glTF + HTML
                    </button>
                    <button
                      type="button"
                      onClick={() => setShowInspectorDrawer((s) => !s)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 text-xs font-medium bg-slate-950 text-slate-200 border border-slate-700 hover:border-amber-400"
                    >
                      Reference Comparison
                    </button>
                  </>
                )}

                {exportNote && (
                  <a
                    href={`/api/artifact?path=${encodeURIComponent(exportNote)}&download=1`}
                    className="text-xs font-mono text-emerald-400 underline"
                  >
                    Download {exportNote.split('/').pop()}
                  </a>
                )}
              </div>
            </div>

            {/* Row 2: Mode-specific controls */}
            {viewportMode === 'hq' && (
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-slate-800">
                <div className="flex flex-wrap items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedId('YOUNG_MASTER');
                      applyPreset('overview', null);
                    }}
                    className={`px-2 py-0.5 text-[11px] font-mono border ${
                      preset === 'overview' ? 'border-amber-400 text-amber-300 bg-slate-800' : 'border-slate-800 bg-slate-950 text-slate-400'
                    }`}
                  >
                    Overview
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedId('YOUNG_MASTER');
                      applyPreset('young_master', null);
                    }}
                    className={`px-2 py-0.5 text-[11px] font-mono border ${
                      preset === 'young_master' ? 'border-amber-400 text-amber-300 bg-slate-800' : 'border-slate-800 bg-slate-950 text-slate-400'
                    }`}
                  >
                    Young Master Focus
                  </button>
                  <select
                    aria-label="Young Master Presentation Style"
                    value={ymStyle}
                    onChange={(e) => handleStyleSelect(e.target.value)}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 border border-slate-700 text-slate-200"
                  >
                    {YOUNG_MASTER_STYLES.map((s) => (
                      <option key={s.id} value={s.id}>
                        Style: {s.label}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Young Master Animation Clip"
                    value={ymClip}
                    onChange={(e) => setYmClip(resolveSafeRigClip(e.target.value).clip)}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 border border-slate-700 text-slate-200"
                  >
                    {VALID_RIG_CLIPS.map((c) => (
                      <option key={c} value={c}>
                        Clip: {c}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center gap-1 overflow-x-auto">
                  {rooms.map((r) => (
                    <button
                      key={r.agent_id}
                      type="button"
                      onClick={() => {
                        setSelectedId(r.agent_id);
                        applyPreset('focus_room', r);
                      }}
                      className={`px-1.5 py-0.5 text-[10px] font-mono border whitespace-nowrap ${
                        selectedId === r.agent_id
                          ? 'bg-slate-800 text-amber-300 border-amber-400'
                          : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-100'
                      }`}
                    >
                      {r.agent_id}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {viewportMode === 'templates' && (
              <div className="flex items-center gap-1.5 overflow-x-auto pt-1.5 border-t border-slate-800">
                {Object.keys(TEMPLATE_SCENE_SPECS).map((tid) => (
                  <button
                    key={tid}
                    type="button"
                    onClick={() => setSelectedTemplateId(tid)}
                    className={`px-2 py-1 text-[11px] font-mono border whitespace-nowrap shrink-0 transition-colors ${
                      selectedTemplateId === tid
                        ? 'bg-slate-800 text-amber-300 border-amber-400'
                        : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-100'
                    }`}
                  >
                    {tid.replace(/_/g, ' ')}
                  </button>
                ))}
              </div>
            )}

            {viewportMode === 'architecture' && (
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1.5 border-t border-slate-800 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <input
                    type="text"
                    aria-label="Architecture Project Name"
                    value={archName}
                    onChange={(e) => setArchName(e.target.value)}
                    className="w-40 px-2 py-1 text-[11px] bg-slate-950 border border-slate-700 text-slate-100"
                  />
                  <label className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-300">
                    Floors
                    <select
                      aria-label="Floors Count"
                      value={archFloors}
                      onChange={(e) => {
                        const n = Number(e.target.value);
                        setArchFloors(n);
                        if (archActiveFloor !== null && archActiveFloor > n) setArchActiveFloor(null);
                      }}
                      className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-slate-200"
                    >
                      {[1, 2, 3, 4, 5].map((n) => (
                        <option key={n} value={n}>
                          {n}F
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-300">
                    Level
                    <select
                      aria-label="Active Floor Cutaway"
                      value={archActiveFloor ?? 'all'}
                      onChange={(e) => setArchActiveFloor(e.target.value === 'all' ? null : Number(e.target.value))}
                      className="px-1.5 py-0.5 bg-slate-950 border border-slate-700 text-slate-200"
                    >
                      <option value="all">All</option>
                      {Array.from({length: archFloors}, (_, i) => i + 1).map((f) => (
                        <option key={f} value={f}>
                          L{f}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="inline-flex items-center gap-1 text-[11px] font-mono text-slate-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={archCutaway}
                      onChange={(e) => setArchCutaway(e.target.checked)}
                      className="accent-amber-500"
                    />
                    Cutaway
                  </label>
                  <select
                    aria-label="Facade Material"
                    value={archMaterial}
                    onChange={(e) => setArchMaterial(e.target.value)}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 border border-slate-700 text-slate-200"
                  >
                    <option value="travertine_stone">Travertine</option>
                    <option value="warm_oak">Warm Oak</option>
                    <option value="brushed_steel">Brushed Steel</option>
                    <option value="architectural_glass">Glazed Curtain</option>
                    <option value="dark_basalt">Dark Basalt</option>
                  </select>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  {(['m', 'ft'] as const).map((u) => (
                    <button
                      key={u}
                      type="button"
                      onClick={() => setArchUnit(u)}
                      className={`px-2 py-0.5 text-[11px] font-mono border ${
                        archUnit === u ? 'bg-slate-800 text-amber-300 border-amber-400' : 'bg-slate-950 text-slate-400 border-slate-800'
                      }`}
                    >
                      {u}
                    </button>
                  ))}
                  {(['day', 'sunset', 'night'] as const).map((l) => (
                    <button
                      key={l}
                      type="button"
                      onClick={() => setArchLighting(l)}
                      className={`px-2 py-0.5 text-[11px] font-mono border ${
                        archLighting === l ? 'bg-slate-800 text-amber-300 border-amber-400' : 'bg-slate-950 text-slate-400 border-slate-800'
                      }`}
                    >
                      {l}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => flyCameraTo([22, 14, 22], [0, archFloors * 1.4, 0])}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 text-slate-300 border border-slate-700 hover:border-amber-400"
                  >
                    3/4 Ext
                  </button>
                  <button
                    type="button"
                    onClick={() => flyCameraTo([0, archFloors * 2.1 + 9, 19], [0, archFloors * 1.1, 0])}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 text-slate-300 border border-slate-700 hover:border-amber-400"
                  >
                    Section
                  </button>
                  <button
                    type="button"
                    onClick={() => flyCameraTo([5.5, 2.3, 16.5], [0, 2.2, 0])}
                    className="px-2 py-0.5 text-[11px] font-mono bg-slate-950 text-slate-300 border border-slate-700 hover:border-amber-400"
                  >
                    Street
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Collapsible Visual Asset Inspector & Architecture Reference Comparison Drawer */}
      {showInspectorDrawer && viewportMode === 'templates' && (
        <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800 pb-2">
            <h3 className="text-sm font-semibold text-slate-100">Visual Asset Inspector Registry</h3>
            <span className="text-xs font-mono text-slate-400 tabular-nums">{assetRegistry.length} assets</span>
          </div>
          {assetRegistry.length === 0 ? (
            <p className="text-xs text-slate-400">Export any template or run Director to populate tracked glTF assets.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs font-mono">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    <th className="py-2 px-3">Asset ID</th>
                    <th className="py-2 px-3">Source</th>
                    <th className="py-2 px-3">Format</th>
                    <th className="py-2 px-3">License</th>
                    <th className="py-2 px-3">File Path</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {assetRegistry.slice(0, 15).map((a) => (
                    <tr key={a.asset_id}>
                      <td className="py-2 px-3 text-amber-400">{a.asset_id}</td>
                      <td className="py-2 px-3 text-slate-200">{a.source}</td>
                      <td className="py-2 px-3 text-slate-300">{a.format}</td>
                      <td className="py-2 px-3 text-emerald-400">{a.license}</td>
                      <td className="py-2 px-3 text-slate-400">{a.file_path}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {showInspectorDrawer && viewportMode === 'architecture' && (
        <div className="border border-slate-800 bg-slate-900/80 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Architecture Reference Comparison Ledger</h3>
              <p className="text-xs text-slate-400">
                Strict separation of verified geometry vs. planning estimates, missing site surveys, assumptions, and client review status.
              </p>
            </div>
            {archSpec && (
              <div className="flex items-center gap-2">
                <a
                  href={`/api/artifact?path=${encodeURIComponent(archSpec.presentation_html_path)}`}
                  className="px-2.5 py-1 text-xs font-mono border border-slate-700 bg-slate-950 text-amber-300 hover:border-amber-400"
                >
                  Open Static Client HTML
                </a>
                <a
                  href={`/api/artifact?path=${encodeURIComponent(archSpec.gltf_path)}&download=1`}
                  className="px-2.5 py-1 text-xs font-mono border border-slate-700 bg-slate-950 text-emerald-300 hover:border-emerald-400"
                >
                  Download glTF
                </a>
              </div>
            )}
          </div>

          {!archSpec ? (
            <p className="text-xs text-slate-400">
              Click <span className="text-amber-400 font-semibold">Export Arch glTF + HTML</span> in the viewport dock to generate the full client review ledger.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
              <div className="border border-slate-800 bg-slate-950 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-emerald-400">VERIFIED INPUTS</div>
                {archSpec.reference_comparison.verified.map((v) => (
                  <div key={v.item} className="text-slate-300">
                    <span className="text-slate-100">{v.item}:</span> {v.value}
                  </div>
                ))}
              </div>
              <div className="border border-slate-800 bg-slate-950 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-amber-400">ESTIMATED RATIOS</div>
                {archSpec.reference_comparison.estimated.map((e) => (
                  <div key={e.item} className="text-slate-300">
                    <span className="text-slate-100">{e.item}:</span> {e.value}
                  </div>
                ))}
              </div>
              <div className="border border-slate-800 bg-slate-950 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-red-400">MISSING FIELD DATA</div>
                {archSpec.reference_comparison.missing.map((m) => (
                  <div key={m} className="text-slate-300">
                    • {m}
                  </div>
                ))}
              </div>
              <div className="border border-slate-800 bg-slate-950 p-3 space-y-1.5">
                <div className="font-mono font-semibold text-slate-200">APPROVAL &amp; ASSUMPTIONS</div>
                <div className="font-mono text-amber-300">{archSpec.reference_comparison.client_approval.status}</div>
                {archSpec.reference_comparison.assumptions.map((a) => (
                  <div key={a} className="text-slate-400">
                    • {a}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
