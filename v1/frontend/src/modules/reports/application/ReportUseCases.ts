import type { IReportRepository } from '../domain/IReportRepository'

export class ReportUseCases {
  constructor(private readonly repository: IReportRepository) {}

  listDatasets() {
    return this.repository.listDatasets()
  }

  listRuns() {
    return this.repository.listRuns()
  }

  getDatasetRange(datasetId: string) { return this.repository.getDatasetRange(datasetId) }
  startRun(runId: string, request: Parameters<IReportRepository['startRun']>[1]) { return this.repository.startRun(runId, request) }
  getEvents(runId: string) { return this.repository.getEvents(runId) }

  generate(datasetIds: string[]) {
    return this.repository.generate(datasetIds)
  }

  getReport(runId: string) {
    return this.repository.getReport(runId)
  }

  getDetail(runId: string) {
    return this.repository.getDetail(runId)
  }
}
