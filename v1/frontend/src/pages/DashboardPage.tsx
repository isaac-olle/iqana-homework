import { useEffect, useState } from 'react'
import { FileText, History } from 'lucide-react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import { useReports } from '../modules/reports/ReportsContext'
import type { RunSummary } from '../modules/reports/domain/Report'
import { HistoryCharts } from './HistoryPage'

export function DashboardPage() {
  const location = useLocation()
  const reports = useReports()
  const [runs, setRuns] = useState<RunSummary[]>([])
  const isHistory = location.pathname === '/reports'
  useEffect(() => {
    const loadRuns = () => { reports.listRuns().then(setRuns).catch(() => undefined) }
    loadRuns()
    const refresh = () => loadRuns()
    window.addEventListener('iqana:report-finished', refresh)
    return () => window.removeEventListener('iqana:report-finished', refresh)
  }, [reports, location.pathname])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span className="brand-mark">I</span><span>iqana</span></div>
        <div className="workspace-label">RESEARCH WORKSPACE</div>
        <NavLink className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} to="/reports/new">
          <FileText size={17} /> Generate reports
        </NavLink>
        <NavLink end className={({ isActive }) => isActive ? 'nav-item active' : 'nav-item'} to="/reports">
          <History size={17} /> Report history
        </NavLink>
        <div className="sidebar-bottom"><span className="status-dot" /> API workspace connected</div>
      </aside>
      <main className="main-content">
        <header className="topbar">
          <div><div className="eyebrow">MULTI-AGENT ANALYTICS</div><h1>{isHistory ? 'Report history' : 'Generate reports'}</h1></div>
          <span />
        </header>
        <div className="page-content">
          <Outlet />
          {!isHistory && <section className="dashboard-overview"><div className="section-heading"><div><h2>Pipeline overview</h2><p>Execution performance from the latest runs.</p></div></div>{runs.length > 0 ? <HistoryCharts runs={runs.slice(0, 8)} /> : <div className="empty-state dashboard-empty">No runs yet. Generate a report to populate the charts.</div>}</section>}
        </div>
      </main>
    </div>
  )
}
