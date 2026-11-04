import type { RunStatusVM } from '@/types/viewModels'

/** Absence of an artifact is not evidence that the feature is unimplemented. */
export function resultAvailability(run: RunStatusVM | null | undefined): string {
  if (!run) return '尚未选择运行，请从项目首页打开已有项目，或导入文本开始分析。'
  if (run.status === 'FAILED') return `本次运行失败，未发布新结果。${run.error?.message ?? '请查看运行状态中的错误码。'}`
  if (run.reviewRequired) return '存在待复核项，请前往结构确认页面处理；复核完成前不会生成结果。'
  if (run.status === 'RUNNING') return '任务正在执行，结果尚未发布。请查看运行状态并等待完成。'
  if (run.status === 'COMPLETED') return '运行已完成，但当前所需产物不可用，请刷新并查看校验报告。'
  return '尚未生成结果，请前往结构确认页面继续台词分析或生成剧本。'
}
