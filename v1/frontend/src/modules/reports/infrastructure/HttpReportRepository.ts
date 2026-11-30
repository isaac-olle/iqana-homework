import type { Dataset, DatasetRange, GenerateResult, PipelineEvent, RunDetail, RunRequest, RunSummary } from '../domain/Report'
import type { IReportRepository } from '../domain/IReportRepository'

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init)
  if (!response.ok) {
    const detail = await response.text()
    throw new Error(detail || `Request failed with ${response.status}`)
  }
  return response.json() as Promise<T>
}

export class HttpReportRepository implements IReportRepository {
  listDatasets() {
    return request<Dataset[]>('/api/datasets')
  }

  listRuns() {
    return request<RunSummary[]>('/api/runs')
  }

  getDatasetRange(datasetId: string) {
    return request<DatasetRange>(`/api/datasets/${encodeURIComponent(datasetId)}/range`)
  }

  startRun(runId: string, payload: RunRequest) {
    return request<{ run_id: string; status: string }>(`/api/runs/${encodeURIComponent(runId)}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
    })
  }

  getEvents(runId: string) {
    return request<PipelineEvent[]>(`/api/runs/${encodeURIComponent(runId)}/events`)
  }

  async generate(datasetIds: string[]) {
    const result = await request<{ results: GenerateResult[] }>('/api/runs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ dataset_ids: datasetIds }),
    })
    return result.results
  }

  async getReport(runId: string) {
    const response = await fetch(`/api/runs/${encodeURIComponent(runId)}/report`)
    if (!response.ok) throw new Error('No s’ha pogut carregar l’informe')
    return response.text()
  }

  getDetail(runId: string) {
    return request<RunDetail>(`/api/runs/${encodeURIComponent(runId)}/detail`)
  }
}
