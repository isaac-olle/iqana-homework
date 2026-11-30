import type { Dataset, DatasetRange, GenerateResult, PipelineEvent, RunDetail, RunRequest, RunSummary } from './Report'

export interface IReportRepository {
  listDatasets(): Promise<Dataset[]>
  listRuns(): Promise<RunSummary[]>
  getDatasetRange(datasetId: string): Promise<DatasetRange>
  startRun(runId: string, request: RunRequest): Promise<{ run_id: string; status: string }>
  getEvents(runId: string): Promise<PipelineEvent[]>
  generate(datasetIds: string[]): Promise<GenerateResult[]>
  getReport(runId: string): Promise<string>
  getDetail(runId: string): Promise<RunDetail>
}
