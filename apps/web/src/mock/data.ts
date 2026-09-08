import type {
  MockProject as Project,
  MockSourceSpan as SourceSpan,
  MockCharacter as Character,
  MockScene as Scene,
  MockDialogueLine as DialogueLine,
  MockScreenplayBlock as ScreenplayBlock,
  MockScreenplayScene as ScreenplayScene,
  MockScreenplay as Screenplay,
  MockRolebook as Rolebook,
  MockCorrectionRule as CorrectionRule,
  MockValidationReport as ValidationReport,
  MockStoryStructure as StoryStructure,
  MockAgentRun as AgentRun,
} from './types'

// ============= Projects =============

export const mockProjects: Project[] = [
  {
    id: 'proj_demo',
    name: '暗巷追踪·第一章',
    target_format: 'short_drama',
    status: 'SCREENPLAY_READY',
    current_version: 3,
    created_at: '2026-09-02T10:00:00Z',
    updated_at: '2026-09-03T16:30:00Z',
  },
  {
    id: 'proj_002',
    name: '雾都迷案·第三章',
    target_format: 'short_drama',
    status: 'ANALYZED',
    current_version: 1,
    created_at: '2026-09-03T09:15:00Z',
    updated_at: '2026-09-03T14:00:00Z',
  },
]

// ============= Source Spans =============

export const mockSourceSpans: SourceSpan[] = [
  { id: 'src:doc_01:001:0038', document_id: 'doc_01', chapter_index: 1, paragraph_index: 38,
    original_text: '夜幕低垂，林澈拉着苏晚钻进了城中村的一条旧巷。巷子两侧的墙壁斑驳剥落，头顶的电线交错如蛛网。远处传来急促的脚步声，显然追兵已经不远了。',
    normalized_text: '夜幕低垂，林澈拉着苏晚钻进了城中村的一条旧巷。巷子两侧的墙壁斑驳剥落，头顶的电线交错如蛛网。远处传来急促的脚步声，显然追兵已经不远了。',
    text: '夜幕低垂，林澈拉着苏晚钻进了城中村的一条旧巷。巷子两侧的墙壁斑驳剥落，头顶的电线交错如蛛网。远处传来急促的脚步声，显然追兵已经不远了。',
    raw_char_start: 980, raw_char_end: 1120, source_version: 1 },
  { id: 'src:doc_01:001:0039', document_id: 'doc_01', chapter_index: 1, paragraph_index: 39,
    original_text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？连这种地方都要躲。"',
    normalized_text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？连这种地方都要躲。"',
    text: '苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？连这种地方都要躲。"',
    raw_char_start: 1120, raw_char_end: 1210, source_version: 1 },
  { id: 'src:doc_01:001:0040', document_id: 'doc_01', chapter_index: 1, paragraph_index: 40,
    original_text: '林澈没有回头，只低声道："现在不是解释的时候。等甩掉他们，我什么都不瞒你。"',
    normalized_text: '林澈没有回头，只低声道："现在不是解释的时候。等甩掉他们，我什么都不瞒你。"',
    text: '林澈没有回头，只低声道："现在不是解释的时候。等甩掉他们，我什么都不瞒你。"',
    raw_char_start: 1210, raw_char_end: 1310, source_version: 1 },
  { id: 'src:doc_01:001:0041', document_id: 'doc_01', chapter_index: 1, paragraph_index: 41,
    original_text: '脚步声越来越近，苏晚攥紧拳头，跟上了林澈。她知道此刻无论问什么，他都不会松口。',
    normalized_text: '脚步声越来越近，苏晚攥紧拳头，跟上了林澈。她知道此刻无论问什么，他都不会松口。',
    text: '脚步声越来越近，苏晚攥紧拳头，跟上了林澈。她知道此刻无论问什么，他都不会松口。',
    raw_char_start: 1310, raw_char_end: 1382, source_version: 1 },
  { id: 'src:doc_01:001:0042', document_id: 'doc_01', chapter_index: 1, paragraph_index: 42,
    original_text: '巷子尽头是一堵死墙，林澈突然停下，转身看着苏晚，眼中闪过一丝愧疚。"如果我有三长两短，"他说，"你去找一个叫周叔的人，他会安排你。"',
    normalized_text: '巷子尽头是一堵死墙，林澈突然停下，转身看着苏晚，眼中闪过一丝愧疚。"如果我有三长两短，"他说，"你去找一个叫周叔的人，他会安排你。"',
    text: '巷子尽头是一堵死墙，林澈突然停下，转身看着苏晚，眼中闪过一丝愧疚。"如果我有三长两短，"他说，"你去找一个叫周叔的人，他会安排你。"',
    raw_char_start: 1382, raw_char_end: 1568, source_version: 1 },
  { id: 'src:doc_01:001:0043', document_id: 'doc_01', chapter_index: 1, paragraph_index: 43,
    original_text: '苏晚心里一沉，"你在说什么？什么三长两短——林澈，你给我说清楚！"',
    normalized_text: '苏晚心里一沉，"你在说什么？什么三长两短——林澈，你给我说清楚！"',
    text: '苏晚心里一沉，"你在说什么？什么三长两短——林澈，你给我说清楚！"',
    raw_char_start: 1568, raw_char_end: 1660, source_version: 1 },
  { id: 'src:doc_01:001:0044', document_id: 'doc_01', chapter_index: 1, paragraph_index: 44,
    original_text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
    normalized_text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
    text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
    raw_char_start: 1660, raw_char_end: 1760, source_version: 1 },
]

// ============= Characters =============

export const mockCharacters: Character[] = [
  {
    id: 'char_linche',
    canonical_name: '林澈',
    name: '林澈',
    aliases: ['林澈', '林少', '少爷'],
    role_type: 'protagonist',
    traits: ['沉默寡言', '行动果决', '对苏晚有保护欲'],
    knowledge: ['追兵身份', '周叔的存在', '自己的危险处境'],
    confidence: 0.95,
    review_status: 'CONFIRMED',
  },
  {
    id: 'char_suwan',
    canonical_name: '苏晚',
    name: '苏晚',
    aliases: ['苏晚', '小晚'],
    role_type: 'protagonist',
    traits: ['性格直率', '观察力强', '情绪外露'],
    knowledge: ['不知林澈具体惹了谁', '感到被蒙在鼓里'],
    confidence: 0.92,
    review_status: 'CONFIRMED',
  },
  {
    id: 'char_zhou',
    canonical_name: '周叔',
    name: '周叔',
    aliases: ['周叔', '老周'],
    role_type: 'supporting',
    traits: ['神秘', '可靠'],
    knowledge: ['林澈的底细', '安全渠道'],
    confidence: 0.78,
    review_status: 'CONFIRMED',
  },
  {
    id: 'char_pursuer',
    canonical_name: '追兵',
    name: '追兵',
    aliases: ['追兵', '黑衣人'],
    role_type: 'extra',
    traits: ['行动迅速', '组织性'],
    knowledge: [],
    confidence: 0.72,
    review_status: 'PENDING',
  },
]

// ============= Scenes =============

export const mockScenes: Scene[] = [
  {
    id: 'scene_001',
    chapter_id: 'chapter_001',
    source_span_ids: ['src:doc_01:001:0038', 'src:doc_01:001:0039'],
    location: '城中旧巷',
    time_of_day: 'NIGHT',
    cast_ids: ['char_linche', 'char_suwan'],
    summary: '两人躲避追踪进入旧巷，苏晚质问林澈。',
    beats: [
      { id: 'beat_01', text: '两人进入旧巷' },
      { id: 'beat_02', text: '苏晚甩手质问' },
    ],
    boundary_reason: 'location_and_event_goal',
    confidence: 0.93,
  },
  {
    id: 'scene_002',
    chapter_id: 'chapter_001',
    source_span_ids: ['src:doc_01:001:0040', 'src:doc_01:001:0041'],
    location: '城中旧巷·深处',
    time_of_day: 'NIGHT',
    cast_ids: ['char_linche', 'char_suwan'],
    summary: '追兵逼近，苏晚被迫跟上林澈。',
    beats: [
      { id: 'beat_03', text: '脚步声逼近' },
      { id: 'beat_04', text: '苏晚妥协跟上' },
    ],
    boundary_reason: 'tension_escalation',
    confidence: 0.88,
  },
  {
    id: 'scene_003',
    chapter_id: 'chapter_001',
    source_span_ids: ['src:doc_01:001:0042', 'src:doc_01:001:0043', 'src:doc_01:001:0044'],
    location: '城中旧巷·死巷尽头',
    time_of_day: 'NIGHT',
    cast_ids: ['char_linche', 'char_suwan', 'char_pursuer'],
    summary: '死巷尽头，林澈交代后路，追兵到达，林澈迎出。',
    beats: [
      { id: 'beat_05', text: '林澈交代周叔后路' },
      { id: 'beat_06', text: '苏晚追问遭拒' },
      { id: 'beat_07', text: '追兵到达，林澈迎出' },
    ],
    boundary_reason: 'location_and_event_goal',
    confidence: 0.91,
  },
]

// ============= Dialogue Lines =============

export const mockDialogueLines: DialogueLine[] = [
  {
    id: 'line_001',
    scene_id: 'scene_001',
    speaker_id: 'char_suwan',
    speaker_type: 'CHARACTER',
    text: '你到底惹了什么人？连这种地方都要躲。',
    emotion: '愤怒且紧张',
    cue_before: '苏晚甩开林澈的手，背靠墙壁喘息',
    source_span_ids: ['src:doc_01:001:0039'],
    evidence_level: 'E1',
    confidence: 0.92,
    review_status: 'CONFIRMED',
  },
  {
    id: 'line_002',
    scene_id: 'scene_001',
    speaker_id: 'char_linche',
    speaker_type: 'CHARACTER',
    text: '现在不是解释的时候。等甩掉他们，我什么都不瞒你。',
    emotion: '低沉且坚定',
    cue_before: '林澈没有回头，低声说',
    source_span_ids: ['src:doc_01:001:0040'],
    evidence_level: 'E1',
    confidence: 0.95,
    review_status: 'CONFIRMED',
  },
  {
    id: 'line_003',
    scene_id: 'scene_002',
    speaker_id: 'char_suwan',
    speaker_type: 'INNER_VOICE',
    text: '此刻无论问什么，他都不会松口。',
    emotion: '无奈',
    cue_before: '（苏晚内心活动）',
    source_span_ids: ['src:doc_01:001:0041'],
    evidence_level: 'E5',
    confidence: 0.80,
    review_status: 'CONFIRMED',
  },
  {
    id: 'line_004',
    scene_id: 'scene_003',
    speaker_id: 'char_linche',
    speaker_type: 'CHARACTER',
    text: '如果我有三长两短，你去找一个叫周叔的人，他会安排你。',
    emotion: '愧疚且严肃',
    cue_before: '林澈突然停下，转身看着苏晚',
    source_span_ids: ['src:doc_01:001:0042'],
    evidence_level: 'E1',
    confidence: 0.90,
    review_status: 'CONFIRMED',
  },
  {
    id: 'line_005',
    scene_id: 'scene_003',
    speaker_id: 'char_suwan',
    speaker_type: 'CHARACTER',
    text: '你在说什么？什么三长两短——林澈，你给我说清楚！',
    emotion: '急切且恐惧',
    cue_before: '苏晚心里一沉',
    source_span_ids: ['src:doc_01:001:0043'],
    evidence_level: 'E2',
    confidence: 0.86,
    review_status: 'CONFIRMED',
  },
  {
    id: 'line_006',
    scene_id: 'scene_003',
    speaker_id: 'char_pursuer',
    speaker_type: 'CHARACTER',
    text: '别跑了，林澈，我们老板想跟你谈谈。',
    emotion: '阴冷且得意',
    cue_before: '追兵头目走近，手电照向林澈',
    source_span_ids: [],
    evidence_level: 'E4',
    confidence: 0.65,
    review_status: 'PENDING',
  },
]

// ============= Screenplay =============

export const mockScreenplayScenes: ScreenplayScene[] = [
  {
    id: 'sp_scene_001',
    source_scene_id: 'scene_001',
    cast_ids: ['char_linche', 'char_suwan'],
    blocks: [
      {
        id: 'blk_001_001',
        scene_id: 'scene_001',
        block_type: 'heading',
        line_id: null,
        speaker_id: null,
        text: '第一场 · 城中旧巷 · 夜',
        source_span_ids: ['src:doc_01:001:0038'],
        transformation_type: 'VISUALIZE',
        confidence: 0.95,
        rationale: null,
      },
      {
        id: 'blk_001_002',
        scene_id: 'scene_001',
        block_type: 'action',
        line_id: null,
        speaker_id: null,
        text: '夜幕低垂。林澈拉着苏晚快步钻入城中村一条斑驳旧巷，两侧墙壁剥落，头顶电线交错如蛛网。远处传来急促脚步声。',
        source_span_ids: ['src:doc_01:001:0038'],
        transformation_type: 'QUOTE',
        confidence: 0.93,
        rationale: null,
      },
      {
        id: 'blk_001_003',
        scene_id: 'scene_001',
        block_type: 'dialogue',
        line_id: 'line_001',
        speaker_id: 'char_suwan',
        text: '你到底惹了什么人？连这种地方都要躲。',
        source_span_ids: ['src:doc_01:001:0039'],
        transformation_type: 'QUOTE',
        confidence: 0.92,
        rationale: null,
      },
      {
        id: 'blk_001_004',
        scene_id: 'scene_001',
        block_type: 'action',
        line_id: null,
        speaker_id: null,
        text: '苏晚甩开林澈的手，背靠墙壁喘息。',
        source_span_ids: ['src:doc_01:001:0039'],
        transformation_type: 'QUOTE',
        confidence: 0.90,
        rationale: null,
      },
      {
        id: 'blk_001_005',
        scene_id: 'scene_001',
        block_type: 'dialogue',
        line_id: 'line_002',
        speaker_id: 'char_linche',
        text: '现在不是解释的时候。等甩掉他们，我什么都不瞒你。',
        source_span_ids: ['src:doc_01:001:0040'],
        transformation_type: 'QUOTE',
        confidence: 0.95,
        rationale: null,
      },
    ],
  },
  {
    id: 'sp_scene_002',
    source_scene_id: 'scene_002',
    cast_ids: ['char_linche', 'char_suwan'],
    blocks: [
      {
        id: 'blk_002_001',
        scene_id: 'scene_002',
        block_type: 'heading',
        line_id: null,
        speaker_id: null,
        text: '第二场 · 旧巷深处 · 夜',
        source_span_ids: ['src:doc_01:001:0040'],
        transformation_type: 'VISUALIZE',
        confidence: 0.90,
        rationale: null,
      },
      {
        id: 'blk_002_002',
        scene_id: 'scene_002',
        block_type: 'action',
        line_id: null,
        speaker_id: null,
        text: '脚步声越来越近。苏晚攥紧拳头，跟上林澈。',
        source_span_ids: ['src:doc_01:001:0041'],
        transformation_type: 'COMPRESS',
        confidence: 0.88,
        rationale: '压缩原段叙述节奏',
      },
      {
        id: 'blk_002_003',
        scene_id: 'scene_002',
        block_type: 'voice_over',
        line_id: 'line_003',
        speaker_id: 'char_suwan',
        text: '此刻无论问什么，他都不会松口。',
        source_span_ids: ['src:doc_01:001:0041'],
        transformation_type: 'PARAPHRASE',
        confidence: 0.80,
        rationale: '内心活动转为旁白',
      },
    ],
  },
  {
    id: 'sp_scene_003',
    source_scene_id: 'scene_003',
    cast_ids: ['char_linche', 'char_suwan', 'char_pursuer'],
    blocks: [
      {
        id: 'blk_003_001',
        scene_id: 'scene_003',
        block_type: 'heading',
        line_id: null,
        speaker_id: null,
        text: '第三场 · 死巷尽头 · 夜',
        source_span_ids: ['src:doc_01:001:0042'],
        transformation_type: 'VISUALIZE',
        confidence: 0.91,
        rationale: null,
      },
      {
        id: 'blk_003_002',
        scene_id: 'scene_003',
        block_type: 'action',
        line_id: null,
        speaker_id: null,
        text: '巷子尽头是一堵死墙。林澈突然停下，转身看着苏晚，眼中闪过一丝愧疚。',
        source_span_ids: ['src:doc_01:001:0042'],
        transformation_type: 'QUOTE',
        confidence: 0.92,
        rationale: null,
      },
      {
        id: 'blk_003_003',
        scene_id: 'scene_003',
        block_type: 'dialogue',
        line_id: 'line_004',
        speaker_id: 'char_linche',
        text: '如果我有三长两短，你去找一个叫周叔的人，他会安排你。',
        source_span_ids: ['src:doc_01:001:0042'],
        transformation_type: 'QUOTE',
        confidence: 0.90,
        rationale: null,
      },
      {
        id: 'blk_003_004',
        scene_id: 'scene_003',
        block_type: 'dialogue',
        line_id: 'line_005',
        speaker_id: 'char_suwan',
        text: '你在说什么？什么三长两短——林澈，你给我说清楚！',
        source_span_ids: ['src:doc_01:001:0043'],
        transformation_type: 'QUOTE',
        confidence: 0.86,
        rationale: null,
      },
      {
        id: 'blk_003_005',
        scene_id: 'scene_003',
        block_type: 'action',
        line_id: null,
        speaker_id: null,
        text: '巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。',
        source_span_ids: ['src:doc_01:001:0044'],
        transformation_type: 'QUOTE',
        confidence: 0.91,
        rationale: null,
      },
      {
        id: 'blk_003_006',
        scene_id: 'scene_003',
        block_type: 'dialogue',
        line_id: 'line_006',
        speaker_id: 'char_pursuer',
        text: '别跑了，林澈，我们老板想跟你谈谈。',
        source_span_ids: [],
        transformation_type: 'ADDITION',
        confidence: 0.65,
        rationale: '原文明示追兵到达但无对白，AI 补充对峙台词增强戏剧冲突',
      },
    ],
  },
]

export const mockScreenplay: Screenplay = {
  schema_version: '0.1',
  project_id: 'proj_demo',
  version: 3,
  scenes: mockScreenplayScenes,
}

// ============= Rolebook: 苏晚 =============

export const mockRolebookSuwan: Rolebook = {
  character_id: 'char_suwan',
  character_name: '苏晚',
  scene_entries: [
    { scene_id: 'scene_001', scene_number: 1, goal: '质问林澈，弄清真相', location: '城中旧巷' },
    { scene_id: 'scene_002', scene_number: 2, goal: '被迫跟上林澈，内心挣扎', location: '旧巷深处' },
    { scene_id: 'scene_003', scene_number: 3, goal: '逼问林澈说清楚，保护自己', location: '死巷尽头' },
  ],
  line_ids: ['line_001', 'line_003', 'line_005'],
  lines: [
    {
      line_id: 'line_001',
      scene_id: 'scene_001',
      text: '你到底惹了什么人？连这种地方都要躲。',
      emotion: '愤怒且紧张',
      cue_before: '苏晚甩开林澈的手，背靠墙壁喘息',
    },
    {
      line_id: 'line_003',
      scene_id: 'scene_002',
      text: '此刻无论问什么，他都不会松口。',
      emotion: '无奈',
      cue_before: '（苏晚内心活动）',
    },
    {
      line_id: 'line_005',
      scene_id: 'scene_003',
      text: '你在说什么？什么三长两短——林澈，你给我说清楚！',
      emotion: '急切且恐惧',
      cue_before: '苏晚心里一沉',
    },
  ],
  version: 3,
}

// ============= Rolebook: 林澈 =============

export const mockRolebookLinche: Rolebook = {
  character_id: 'char_linche',
  character_name: '林澈',
  scene_entries: [
    { scene_id: 'scene_001', scene_number: 1, goal: '带苏晚摆脱追踪', location: '城中旧巷' },
    { scene_id: 'scene_002', scene_number: 2, goal: '判断追兵距离，继续前行', location: '旧巷深处' },
    { scene_id: 'scene_003', scene_number: 3, goal: '交代后路，独自应对追兵', location: '死巷尽头' },
  ],
  line_ids: ['line_002', 'line_004'],
  lines: [
    {
      line_id: 'line_002',
      scene_id: 'scene_001',
      text: '现在不是解释的时候。等甩掉他们，我什么都不瞒你。',
      emotion: '低沉且坚定',
      cue_before: '林澈没有回头，低声说',
    },
    {
      line_id: 'line_004',
      scene_id: 'scene_003',
      text: '如果我有三长两短，你去找一个叫周叔的人，他会安排你。',
      emotion: '愧疚且严肃',
      cue_before: '林澈突然停下，转身看着苏晚',
    },
  ],
  version: 3,
}

export const mockRolebooks: Record<string, Rolebook> = {
  char_suwan: mockRolebookSuwan,
  char_linche: mockRolebookLinche,
}

// ============= Correction Rules =============

export const mockCorrectionRules: CorrectionRule[] = [
  {
    id: 'rule_20260902_001',
    project_id: 'proj_demo',
    type: 'ALIAS_REMAP',
    scope: 'PROJECT',
    payload: { from_alias: '少爷', to_character_id: 'char_linche' },
    affected_ids: ['scene_001', 'scene_002', 'scene_003', 'rolebook_char_linche'],
    created_by: 'user',
    version: 1,
  },
  {
    id: 'rule_20260902_007',
    project_id: 'proj_demo',
    type: 'REASSIGN_SPEAKER',
    scope: 'SCENE',
    payload: { dialogue_line_id: 'line_018', from_character_id: 'char_linche', to_character_id: 'char_suwan' },
    affected_ids: ['scene_003', 'rolebook_char_linche', 'rolebook_char_suwan'],
    created_by: 'user',
    version: 1,
  },
]

// ============= Validation Report =============

export const mockValidationReport: ValidationReport = {
  project_id: 'proj_demo',
  version: 3,
  issues: [
    {
      code: 'EVIDENCE_MISSING',
      severity: 'warning',
      message: '剧本块 blk_003_006 无 source_span_ids，已标记为 ADDITION',
      scene_id: 'scene_003',
      id: 'blk_003_006',
      suggestion: '确认 AI 补充对白是否合理，或补充原文证据',
    },
    {
      code: 'SPEAKER_LOW_CONFIDENCE',
      severity: 'warning',
      message: 'line_006 说话人置信度 0.65，低于阈值 0.7',
      scene_id: 'scene_003',
      id: 'blk_003_006',
      suggestion: '人工确认追兵头目的台词归属',
    },
    {
      code: 'CHARACTER_ALIAS_CONFLICT',
      severity: 'info',
      message: '"林少" 与 "少爷" 均指向 char_linche，建议统一别名',
      scene_id: null,
      id: null,
      suggestion: '在角色管理中合并别名',
    },
  ],
}

// ============= Story Structure (aggregate) =============

export const mockStoryStructure: StoryStructure = {
  schema_version: '0.1',
  project_id: 'proj_demo',
  version: 1,
  characters: mockCharacters,
  scenes: mockScenes,
  dialogues: mockDialogueLines,
  source_spans: mockSourceSpans,
}

// ============= Agent Run =============

export const mockAgentRun: AgentRun = {
  id: 'run_20260902_001',
  project_id: 'proj_demo',
  phase: 'ADAPT',
  task: 'ADAPT_SCENE',
  status: 'RUNNING',
  progress: 0.62,
  message: 'scene 2/3',
  pending_review_count: 1,
  error: null,
  started_at: '2026-09-03T16:25:00Z',
  finished_at: null,
  token_usage: { input: 8420, output: 3210 },
  latency_ms: 45000,
}

// ============= Original Text (for import preview) =============

export const mockNovelText = `夜幕低垂，林澈拉着苏晚钻进了城中村的一条旧巷。巷子两侧的墙壁斑驳剥落，头顶的电线交错如蛛网。远处传来急促的脚步声，显然追兵已经不远了。

苏晚甩开林澈的手，背靠墙壁喘息，"你到底惹了什么人？连这种地方都要躲。"

林澈没有回头，只低声道："现在不是解释的时候。等甩掉他们，我什么都不瞒你。"

脚步声越来越近，苏晚攥紧拳头，跟上了林澈。她知道此刻无论问什么，他都不会松口。

巷子尽头是一堵死墙，林澈突然停下，转身看着苏晚，眼中闪过一丝愧疚。"如果我有三长两短，"他说，"你去找一个叫周叔的人，他会安排你。"

苏晚心里一沉，"你在说什么？什么三长两短——林澈，你给我说清楚！"

巷口传来手电光柱，追兵已到。林澈一把将苏晚推到墙后阴影中，自己迎了出去。`
