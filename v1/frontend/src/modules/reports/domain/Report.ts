export type Dataset = {
  id: string
  name: string
  description: string
  file: string
}

export type DatasetRange = {
  dataset_id: string
  start_date: string
  end_date: string
  count: number
}

export type RunSummary = {
  run_id: string
  dataset_name: string
  created_at: string
  report_url: string | null
  event_count: number
  duration_seconds: number | null
  step_durations: Record<string, number>
  status: 'completed' | 'failed'
  error: string | null
  headline: string | null
}

export type GenerateResult = {
  dataset_id: string
  run_id?: string
  status: 'completed' | 'failed'
  duration_seconds?: number
  error?: string
}

export type RunRequest = {
  dataset_id: string
  start_date?: string
  end_date?: string
  criticism: boolean
}

export type ReportDetail = {
  runId: string
  markdown: string
}

export type CriticReviewEntry = {
  stage: string
  attempt: number
  accepted: boolean
  duration_seconds: number | null
  objections: string[]
  required_changes: string[]
}

export type CriticReport = {
  run_id: string
  total_reviews: number
  rejected_reviews: number
  retry_count: number
  entries: CriticReviewEntry[]
}

export type PipelineEvent = {
  ts?: string
  run_id?: string
  event?: string
  [key: string]: unknown
}

export type RunDetail = {
  report: string | null
  critic: CriticReport
  events: PipelineEvent[]
}
