import {
  getStoryStructure as apiGetStoryStructure,
  getSourceSpans as apiGetSourceSpans,
  getCharacters as apiGetCharacters,
} from '@/api/client'
import type { MockStoryStructure, MockSourceSpan, MockCharacter } from '@/mock/types'

/**
 * Structure Service
 */

export function getStoryStructure(projectId: string): Promise<MockStoryStructure> {
  return apiGetStoryStructure(projectId)
}

export function getSourceSpans(projectId: string): Promise<MockSourceSpan[]> {
  return apiGetSourceSpans(projectId)
}

export function getCharacters(projectId: string): Promise<MockCharacter[]> {
  return apiGetCharacters(projectId)
}
