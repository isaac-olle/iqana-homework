import { BrowserRouter, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { Component, type ErrorInfo, type ReactNode } from 'react'
import { ReportsProvider } from './modules/reports/ReportsContext'
import { DashboardPage } from './pages/DashboardPage'
import { GenerateReportsPage } from './pages/GenerateReportsPage'
import { HistoryPage } from './pages/HistoryPage'

export default function App() {
  return <AppErrorBoundary><BrowserRouter><ReportsProvider><Routes><Route element={<DashboardPage />}><Route index element={<Navigate to="/reports/new" replace />} /><Route path="reports/new" element={<GenerateReportsRoute />} /><Route path="reports" element={<HistoryPage />} /></Route></Routes></ReportsProvider></BrowserRouter></AppErrorBoundary>
}

function GenerateReportsRoute() {
  const navigate = useNavigate()
  return <GenerateReportsPage onGenerated={() => navigate('/reports')} />
}

class AppErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Iqana frontend error', error, info)
  }

  render() {
    if (this.state.error) {
      return <main className="frontend-error"><h1>Iqana frontend error</h1><p>{this.state.error.message}</p><button onClick={() => window.location.reload()}>Reload</button></main>
    }
    return this.props.children
  }
}
