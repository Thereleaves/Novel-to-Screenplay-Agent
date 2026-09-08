/**
 * Re-export from mock/types for backward compatibility
 *
 * ⚠️ 页面应逐步迁移为直接从 @/mock/types 导入，明确知晓这是 mock 类型
 * 此文件仅为过渡，最终将被移除并替换为 OpenAPI generated types
 */

export type {
  MockPhase as Phase,
  MockTask,
  MockRunStatus as RunStatus,
  MockConfidenceLevel as ConfidenceLevel,
  MockEvidenceLevel as EvidenceLevel,
  MockSpeakerType as SpeakerType,
  MockTransformationType as TransformationType,
  MockBlockType as BlockType,
  MockReviewStatus as ReviewStatus,
  MockProjectStatus as ProjectStatus,
  MockCorrectionType as CorrectionType,
  MockIssueSeverity as IssueSeverity,
  MockExportFormat as ExportFormat,
  MockExportScope as ExportScope,
  MockProject as Project,
  MockSourceSpan as SourceSpan,
  MockCharacter as Character,
  MockBeat as Beat,
  MockScene as Scene,
  MockDialogueLine as DialogueLine,
  MockScreenplayBlock as ScreenplayBlock,
  MockScreenplayScene as ScreenplayScene,
  MockScreenplay as Screenplay,
  MockRolebookSceneEntry as RolebookSceneEntry,
  MockRolebookLine as RolebookLine,
  MockRolebook as Rolebook,
  MockCorrectionRule as CorrectionRule,
  MockValidationIssue as ValidationIssue,
  MockValidationReport as ValidationReport,
  MockRunEvent as RunEvent,
  MockAgentRun as AgentRun,
  MockStoryStructure as StoryStructure,
  MockExportRequest as ExportRequest,
  MockExportResult as ExportResult,
} from '@/mock/types'
