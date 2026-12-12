export const DIRECTOR_STAGE_LIST: readonly string[] = [
  'audience_analysis',
  'learning_objectives',
  'research',
  'script_writing',
  'scene_breakdown',
  'visual_specifications',
  'character_behavior',
  'narration_spec',
  'music_audio',
  'subtitles',
  'shared_timeline',
  'quality_assurance',
  'master_video',
  'review_and_shorts',
] as const;

export const YOUNG_MASTER_STYLES = [
  {id: 'professional_teacher', label: 'Professional Teacher', clip: 'explain_gesture_loop'},
  {id: 'technology_presenter', label: 'Technology Presenter', clip: 'point_visual_right'},
  {id: 'documentary_narrator', label: 'Documentary Narrator', clip: 'idle_breathing'},
  {id: 'motivational_educator', label: 'Motivational Educator', clip: 'nod_emphasize'},
  {id: 'friendly_explainer', label: 'Friendly Explainer', clip: 'explain_gesture_loop'},
] as const;

export const VALID_RIG_CLIPS = [
  'idle_breathing',
  'explain_gesture_loop',
  'point_visual_right',
  'nod_emphasize',
  'turn_to_diagram',
] as const;

export type ValidRigClip = (typeof VALID_RIG_CLIPS)[number];

export interface ArchLightingPalette {
  skyHex: string;
  sunHex: string;
  sunIntensity: number;
  ambientHex: string;
  floorHex: string;
}

export function getArchitectureLightingPalette(mode: 'day' | 'sunset' | 'night'): ArchLightingPalette {
  if (mode === 'sunset') {
    return {
      skyHex: '#1F1629',
      sunHex: '#FB923C',
      sunIntensity: 1.65,
      ambientHex: '#64748B',
      floorHex: '#1B192B',
    };
  }
  if (mode === 'night') {
    return {
      skyHex: '#060B16',
      sunHex: '#60A5FA',
      sunIntensity: 0.75,
      ambientHex: '#1E293B',
      floorHex: '#0B1324',
    };
  }
  return {
    skyHex: '#16263A',
    sunHex: '#FFFBEB',
    sunIntensity: 2.0,
    ambientHex: '#93C5FD',
    floorHex: '#172336',
  };
}

export function convertMetersToUnit(meters: number, unit: 'm' | 'ft'): string {
  if (unit === 'ft') {
    return `${(meters * 3.28084).toFixed(2)} ft`;
  }
  return `${meters.toFixed(2)} m`;
}

export function formatStorageBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 KB';
  if (bytes < 1024 * 1024) {
    return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function resolveSafeRigClip(requestedClip: string): {clip: ValidRigClip; fellBack: boolean} {
  if ((VALID_RIG_CLIPS as readonly string[]).includes(requestedClip)) {
    return {clip: requestedClip as ValidRigClip, fellBack: false};
  }
  return {clip: 'idle_breathing', fellBack: true};
}

export function computeDirectorCompletionPercent(completedStages: string[]): number {
  const unique = new Set(completedStages.filter((s) => DIRECTOR_STAGE_LIST.includes(s)));
  return Math.round((unique.size / DIRECTOR_STAGE_LIST.length) * 100);
}

export function isArchFloorVisible(floorNum: number, activeFloor: number | null, cutaway: boolean): boolean {
  if (activeFloor !== null && floorNum > activeFloor) {
    return false;
  }
  if (cutaway && activeFloor === null && floorNum >= 3) {
    // Allow top floor roof cap transparency/removal while keeping levels visible
    return true;
  }
  return true;
}

export interface TemplatePropBox {
  id: string;
  size: [number, number, number];
  pos: [number, number, number];
  color: string;
}

export const TEMPLATE_SCENE_SPECS: Record<
  string,
  {backdropHex: string; floorHex: string; accentHex: string; props: TemplatePropBox[]}
> = {
  classroom: {
    backdropHex: '#182436',
    floorHex: '#273449',
    accentHex: '#F59E0B',
    props: [
      {id: 'lecture_board', size: [5.4, 2.2, 0.14], pos: [0, 2.1, -4.6], color: '#0F172A'},
      {id: 'podium_desk', size: [1.8, 1.0, 0.9], pos: [-2.1, 0.5, -1.6], color: '#78350F'},
      {id: 'desk_row_a', size: [4.2, 0.72, 0.7], pos: [0, 0.36, 2.4], color: '#475569'},
      {id: 'desk_row_b', size: [4.2, 0.72, 0.7], pos: [0, 0.36, 4.1], color: '#475569'},
    ],
  },
  modern_studio: {
    backdropHex: '#0B1220',
    floorHex: '#162033',
    accentHex: '#38BDF8',
    props: [
      {id: 'cyc_wall', size: [9.0, 4.2, 0.2], pos: [0, 2.1, -5.0], color: '#1E293B'},
      {id: 'presenter_riser', size: [4.4, 0.34, 4.4], pos: [0, 0.17, 0], color: '#334155'},
      {id: 'key_softbox_l', size: [0.3, 1.8, 1.2], pos: [-4.4, 2.6, 1.8], color: '#E2E8F0'},
      {id: 'key_softbox_r', size: [0.3, 1.8, 1.2], pos: [4.4, 2.6, 1.8], color: '#E2E8F0'},
    ],
  },
  science_laboratory: {
    backdropHex: '#0C1821',
    floorHex: '#1B2A38',
    accentHex: '#2DD4BF',
    props: [
      {id: 'lab_bench', size: [4.8, 0.9, 1.2], pos: [0, 0.45, -2.5], color: '#334155'},
      {id: 'containment_hood', size: [2.2, 2.6, 1.1], pos: [-4.2, 1.3, -3.5], color: '#475569'},
      {id: 'optics_rig', size: [1.4, 1.4, 1.4], pos: [3.6, 0.7, -1.6], color: '#0F766E'},
    ],
  },
  technology_environment: {
    backdropHex: '#070D19',
    floorHex: '#0F172A',
    accentHex: '#818CF8',
    props: [
      {id: 'server_rack_a', size: [1.0, 2.8, 1.0], pos: [-4.2, 1.4, -3.6], color: '#1E293B'},
      {id: 'server_rack_b', size: [1.0, 2.8, 1.0], pos: [4.2, 1.4, -3.6], color: '#1E293B'},
      {id: 'holo_table', size: [3.2, 0.85, 1.8], pos: [0, 0.425, -2.4], color: '#312E81'},
    ],
  },
  city_environment: {
    backdropHex: '#132238',
    floorHex: '#253042',
    accentHex: '#FB923C',
    props: [
      {id: 'tower_west', size: [2.6, 6.2, 2.6], pos: [-5.5, 3.1, -4.5], color: '#334155'},
      {id: 'tower_east', size: [2.8, 7.8, 2.8], pos: [5.5, 3.9, -4.8], color: '#475569'},
      {id: 'plaza_stage', size: [5.2, 0.25, 5.2], pos: [0, 0.125, 0], color: '#64748B'},
    ],
  },
  museum: {
    backdropHex: '#171717',
    floorHex: '#262626',
    accentHex: '#D4A017',
    props: [
      {id: 'plinth_left', size: [1.3, 1.3, 1.3], pos: [-3.6, 0.65, -2.2], color: '#404040'},
      {id: 'plinth_right', size: [1.3, 1.3, 1.3], pos: [3.6, 0.65, -2.2], color: '#404040'},
      {id: 'gallery_arch', size: [6.5, 3.6, 0.4], pos: [0, 1.8, -5.2], color: '#334155'},
    ],
  },
  space_environment: {
    backdropHex: '#030712',
    floorHex: '#0B1120',
    accentHex: '#38BDF8',
    props: [
      {id: 'observation_deck', size: [6.2, 0.3, 6.2], pos: [0, 0.15, 0], color: '#1E293B'},
      {id: 'orbital_ring', size: [4.6, 0.4, 0.8], pos: [0, 3.4, -4.2], color: '#334155'},
      {id: 'sensor_mast', size: [0.6, 3.8, 0.6], pos: [-4.4, 1.9, -2.8], color: '#0284C7'},
    ],
  },
  architecture_presentation: {
    backdropHex: '#0F172A',
    floorHex: '#1E293B',
    accentHex: '#34D399',
    props: [
      {id: 'scale_model_table', size: [5.6, 0.8, 5.6], pos: [0, 0.4, -2.2], color: '#334155'},
      {id: 'pavilion_mass', size: [3.2, 2.4, 2.6], pos: [0, 2.0, -2.2], color: '#CBD5E1'},
    ],
  },
  product_demonstration: {
    backdropHex: '#111827',
    floorHex: '#1F2937',
    accentHex: '#F472B6',
    props: [
      {id: 'turntable_plinth', size: [3.2, 0.45, 3.2], pos: [0, 0.225, -2.0], color: '#374151'},
      {id: 'hero_display', size: [1.2, 1.4, 0.8], pos: [2.2, 0.7, -1.8], color: '#6B7280'},
    ],
  },
  cinematic_documentary: {
    backdropHex: '#0B0F17',
    floorHex: '#171E2E',
    accentHex: '#F59E0B',
    props: [
      {id: 'interview_desk', size: [2.4, 0.75, 1.1], pos: [0, 0.375, -1.6], color: '#3F2E21'},
      {id: 'timeline_wall', size: [7.8, 3.2, 0.22], pos: [0, 1.6, -4.4], color: '#1E293B'},
    ],
  },
};
