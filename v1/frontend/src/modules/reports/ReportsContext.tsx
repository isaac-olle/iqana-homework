import { createContext, useContext, useMemo, type ReactNode } from 'react'
import { ReportUseCases } from './application/ReportUseCases'
import { HttpReportRepository } from './infrastructure/HttpReportRepository'

const ReportsContext = createContext<ReportUseCases | null>(null)

export function ReportsProvider({ children }: { children: ReactNode }) {
  const useCases = useMemo(() => new ReportUseCases(new HttpReportRepository()), [])
  return <ReportsContext.Provider value={useCases}>{children}</ReportsContext.Provider>
}

export function useReports() {
  const value = useContext(ReportsContext)
  if (!value) throw new Error('useReports must be used inside ReportsProvider')
  return value
}
