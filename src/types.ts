export interface CliRunEntry {
  id: string;
  command: string;
  ok: boolean;
  exitCode: number;
  stdout: string;
  stderr: string;
  durationMs: number;
  timestamp: string;
}

export interface AgentRecord {
  agent_id: string;
  name: string;
  role: string;
  personality: string;
  capabilities: string[];
  tools: string[];
  permissions: string[];
  health_status: string;
  behavior_state: string;
  current_workload: number;
  active_task_id: string | null;
  workspace_room: string;
  updated_at: string;
}

export interface SpecialistAgentRecord {
  agent_id: string;
  parent_agent_id: string;
  name: string;
  role: string;
  department: string;
  personality: string;
  system_instructions: string;
  capabilities: string[];
  tools: string[];
  permissions: string[];
  input_schema: Record<string, string>;
  output_schema: Record<string, string>;
  execution_limits: {
    max_tokens: number;
    timeout_seconds: number;
    max_retries: number;
  };
  metrics: {
    runs_count: number;
    success_count: number;
    error_count: number;
    avg_duration_ms: number;
    last_error: string | null;
    last_run_at: string | null;
  };
  health_status: string;
  behavior_state: string;
}

export interface WorkforceSummary {
  device_profile: 'MOBILE' | 'DESKTOP' | string;
  profile_policy: string;
  safe_concurrent_workers: number;
  core_count: number;
  specialist_count: number;
  total_workforce: number;
  core_agents: AgentRecord[];
  specialist_agents: SpecialistAgentRecord[];
}

export interface ProjectRecord {
  project_id: string;
  title: string;
  objective: string;
  status: string;
  workspace_path: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  tags?: string[];
  archived?: boolean;
  storage_bytes?: number;
  versions_count?: number;
}

export interface TaskRecord {
  task_id: string;
  project_id: string;
  assigned_agent: string;
  description: string;
  priority: number;
  dependencies: string[];
  output_files: string[];
  status: string;
  created_at: string;
  completed_at: string | null;
  error_info: string | null;
  retry_count: number;
}

export interface EchoMessageRecord {
  message_id: string;
  sender: string;
  receiver: string;
  project_id: string | null;
  message_type: string;
  content: string;
  attachments: string[];
  timestamp: string;
  status: string;
  priority: number;
}

export interface SystemLogRecord {
  log_id: number;
  timestamp: string;
  level: string;
  component: string;
  project_id: string | null;
  message: string;
}

export interface DirectorRunRecord {
  run_id: string;
  project_id: string;
  request_text: string;
  current_stage: string;
  stages_completed: string[];
  stage_states?: Record<string, unknown>;
  artifacts: Record<string, string>;
  status: string;
  error_info?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SceneTemplateSpec {
  template_id: string;
  name: string;
  category: string;
  accent_hex: string;
  props_count: number;
  camera_rig: {
    position: [number, number, number];
    target: [number, number, number];
    fov: number;
  };
  lighting_preset: {
    key_temp: string;
    key_intensity: number;
    fill_hex: string;
    fill_intensity: number;
  };
}

export interface VisualAssetRecord {
  asset_id: string;
  project_id: string | null;
  asset_type: string;
  source: string;
  format: string;
  license: string;
  dimensions: Record<string, unknown>;
  file_path: string;
  usage: Record<string, unknown>;
  created_at: string;
}

export interface ArchitectureFloorSpec {
  floor_number: number;
  elevation_y_m: number;
  elevation_label: string;
  ceiling_height_label: string;
  area_sqm: number;
  area_sqft: number;
  program: string;
  visible: boolean;
  cutaway_open: boolean;
}

export interface ArchitectureSpec {
  project_id?: string;
  project_name: string;
  unit: 'm' | 'ft';
  lighting_mode: 'day' | 'sunset' | 'night';
  lighting: {
    sky_hex: string;
    sun_hex: string;
    sun_intensity: number;
    ambient_hex: string;
    interior_warm?: string;
  };
  cutaway_enabled: boolean;
  active_floor: number | null;
  primary_material: {label: string; hex: string; roughness: number; metalness: number};
  dimensions_m: {width: number; depth: number; floor_height: number; total_height: number};
  dimensions_display: {width: string; depth: string; total_height: string};
  floors: ArchitectureFloorSpec[];
  camera_bookmarks: Array<{
    id: string;
    label: string;
    position: [number, number, number];
    target: [number, number, number];
  }>;
  reference_comparison: {
    project_name: string;
    verified: Array<{item: string; value: string; source: string}>;
    estimated: Array<{item: string; value: string; basis: string}>;
    missing: string[];
    assumptions: string[];
    client_approval: {status: string; approved: boolean; reviewer: string | null; notes: string};
  };
  gltf_path: string;
  spec_path: string;
  presentation_html_path: string;
}

export interface CourseRecord {
  course_id: string;
  project_id: string | null;
  course_title: string;
  target_audience: string;
  difficulty: string;
  language?: string;
  objectives: string[];
  modules: Array<{
    module_index: number;
    title: string;
    lessons: Array<{
      lesson_id: string;
      title: string;
      pedagogical_explanation: string;
      worked_example: string;
      diagram_svg: string;
      quiz: Array<{question: string; options: string[]; answer_index: number}>;
      revision_exercise: string;
      narration_cue: string;
    }>;
  }>;
  verified_claims: Array<{claim_id: string; statement: string; status: string; citation: string}>;
  adaptive_notes: Array<{
    concept: string;
    complexity_flag: string;
    remediation_strategy: string;
    simplified_explanation: string;
  }>;
  course_json_path?: string;
  course_md_path?: string;
  created_at: string;
}

export interface ShortVariationRecord {
  short_id: string;
  platform: string;
  slug: string;
  aspect_ratio: string;
  resolution: string;
  hook: string;
  shortened_script: string;
  selected_scenes: string[];
  caption_safe_area: {top_px: number; bottom_px: number; left_px: number; right_px: number};
  title: string;
  description: string;
  hashtags: string[];
  thumbnail_path: string;
  video_path: string | null;
  music_cue: string | null;
  scene_hash: string;
  render_status: {rendered: boolean; reused_cached_render?: boolean; bytes?: number; resolution?: string};
  approval_status: string;
  public_publish_authorized: boolean;
}

export interface MusicAnalysisResult {
  path?: string;
  relative_path?: string;
  valid_wav: boolean;
  channels: number;
  sample_rate: number;
  duration_seconds: number;
  peak_amplitude?: number;
  peak_dbfs: number;
  rms_dbfs: number;
  silence_ratio: number;
  clipping_samples: number;
  clipping_detected: boolean;
}

export interface ProviderCatalogEntry {
  provider_id: string;
  category: string;
  provider_name: string;
  runtime_requirements: string[];
  supported_platforms: string[];
  model_availability: string;
  code_license: string;
  weight_license: string;
  offline_capable: boolean;
  network_required: boolean;
  resource_requirements: Record<string, unknown>;
  compatibility_status: string;
  notes: string;
}

export interface QualityAuditRecord {
  audit_id: string;
  scope: string;
  project_id: string | null;
  passed: boolean;
  checks: Array<{name: string; category?: string; ok: boolean; detail: string}>;
  repairs?: Array<{target: string; action: string}>;
  retest_passed?: boolean | null;
  backup_path?: string | null;
  created_at: string;
}

export interface WorldRoomSpec {
  agent_id: string;
  room: string;
  wing: string;
  behavior_state: string;
  health_status: string;
  current_workload: number;
  angle_deg: number;
  color_hex: string;
  position: [number, number, number];
  facing_yaw_rad: number;
}

export interface YoungMasterSpec {
  character_id: string;
  role: string;
  age: number;
  hair: string;
  eyewear: string;
  facial_hair: string;
  wardrobe: {
    jacket: string;
    shirt: string;
    trousers: string;
    footwear: string;
  };
  continuity_locked: boolean;
  phase_4_runtime: string;
}

export interface StudioSnapshot {
  status: {
    studio: string;
    version: string;
    initialized: boolean;
    offline_only: boolean;
    db_path: string;
    counts: {
      agents?: number;
      projects?: number;
      tasks?: number;
      messages?: number;
      system_logs?: number;
    };
    echo: {
      status: string;
      total_messages?: number;
      delivered?: number;
      failed?: number;
    };
    resources: {
      architecture?: string;
      cpu_cores?: number;
      ram_available_mb?: number | null;
      ram_total_mb?: number | null;
      disk_free_gb?: number;
      python_version?: string;
      is_termux?: boolean;
    };
  };
  agents: AgentRecord[];
  workforce?: WorkforceSummary;
  projects: ProjectRecord[];
  projectsEnriched?: ProjectRecord[];
  echoStatus: {
    status: string;
    total_messages: number;
    queued: number;
    delivered: number;
    acknowledged: number;
    failed: number;
    registered_subscribers: string[];
  };
  messages: EchoMessageRecord[];
  logs: SystemLogRecord[];
  doctor: {
    healthy: boolean;
    checks: Array<{name: string; ok: boolean; detail: string}>;
    tools: Record<string, string>;
  };
  inspect: {
    python_files: number;
    total_python_lines: number;
    syntax_errors: string[];
    registered_tools?: number;
    ai_runtime_available?: boolean;
    models_registered?: number;
    git_available: boolean;
  };
  aiStatus?: {
    runtime: {
      backend: string;
      mode: string;
      available: boolean;
      single_model_mode: boolean;
      default_context_size: number;
    };
    models_registered: number;
    models_loaded: number;
    resources: {
      ram_available_mb?: number | null;
      max_ram_budget_mb?: number;
      recommended_threads?: number;
    };
  };
  providerStatus?: {
    active_provider: string;
    active_endpoint: string;
    selection_mode: string;
    fallback_enabled: boolean;
    providers: Record<
      string,
      {
        provider_name: string;
        endpoint_mode: string;
        available: boolean;
        configured: boolean;
        base_url: string;
        version?: string | null;
        error?: string | null;
        experimental?: boolean;
        recommended?: boolean;
      }
    >;
  };
  worldStatus?: {
    phase: string;
    headquarters_rooms: WorldRoomSpec[];
    permanent_characters: YoungMasterSpec[];
  };
  directorRuns?: DirectorRunRecord[];
  sceneTemplates?: SceneTemplateSpec[];
  assetRegistry?: VisualAssetRecord[];
  courses?: CourseRecord[];
  providersCatalog?: {
    host_architecture: string;
    device_profile: string;
    categories_covered: string[];
    category_count: number;
    provider_count: number;
    ready_count: number;
    providers: ProviderCatalogEntry[];
    probed_at: string;
  };
  qualityAudits?: QualityAuditRecord[];
}
