import type { MockStoryStructure, MockSourceSpan, MockCharacter, MockDialogueLine } from '@/mock/types'
import { mockStoryStructure, mockSourceSpans, mockCharacters, mockDialogueLines } from '@/mock/data'

export function getStoryStructure(projectId?: string): MockStoryStructure {
  if (projectId && mockStoryStructure.project_id !== projectId) {
    return { ...mockStoryStructure, project_id: projectId }
  }
  return mockStoryStructure
}

export function getSourceSpans(): MockSourceSpan[] {
  return mockSourceSpans
}

export function getCharacters(): MockCharacter[] {
  return mockCharacters
}

export function getDialogueLines(): MockDialogueLine[] {
  return mockDialogueLines
}
