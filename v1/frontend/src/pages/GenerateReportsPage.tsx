import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, CheckCircle2, Circle, Info, LoaderCircle, Play, X } from 'lucide-react'
import type { Dataset, DatasetRange, PipelineEvent, RunSummary } from '../modules/reports/domain/Report'
import { useReports } from '../modules/reports/ReportsContext'

const FLOW_STEPS = ['context', 'plan', 'metrics', 'data analysis', 'insights', 'report']

function clampDate(value: string, minimum: string, maximum: string) {
  return value < minimum ? minimum : value > maximum ? maximum : value
}

function agentState(agent: string, events: PipelineEvent[]) {
  const completed = events.some((event) => event.event === `${agent} set`)
  const started = events.some((event) => event.event === `${agent} started`)
  return completed ? 'done' : started ? 'active' : 'pending'
}

function PipelineDiagram({ events, criticism, completed, failed }: { events: PipelineEvent[]; criticism: boolean; completed: boolean; failed: boolean }) {
  const criticEvents = events.filter((event) => event.event === 'critic started' || event.event === 'critic set')
  const latestCriticEvent = criticEvents[criticEvents.length - 1]
  const criticActive = latestCriticEvent?.event === 'critic started'
  const criticStatus = completed ? 'done' : criticActive ? 'active' : 'pending'
  const criticLabel = completed ? 'Reviews complete' : criticActive ? `Reviewing ${String(latestCriticEvent?.stage || '').replace('critic/', '')}` : criticEvents.length ? 'Review completed · awaiting next step' : 'Will review context, plan, data analysis and insights'
  return <div className="pipeline-architecture"><div className="pipeline-main"><div className="pipeline-flow">{FLOW_STEPS.map((step, index) => { const state = agentState(step, events); return <div className="pipeline-node-group" key={step}><div className={`pipeline-node ${state}`}><div>{state === 'done' ? <CheckCircle2 size={17} /> : state === 'active' ? <LoaderCircle className="spin" size={17} /> : <Circle size={17} />}</div><strong>{step}</strong><small>{state === 'done' ? 'Completed' : state === 'active' ? 'Running' : 'Waiting'}</small></div>{index < FLOW_STEPS.length - 1 && <ArrowRight className="pipeline-arrow" size={19} />}</div> })}</div></div>{criticism && <div className={`critic-rail ${criticStatus}`}><div className="critic-rail-line" /><div className="critic-rail-content">{criticStatus === 'done' ? <CheckCircle2 size={20} /> : criticStatus === 'active' ? <LoaderCircle className="spin" size={20} /> : <Circle size={20} />}<div><small>QUALITY GATE</small><strong>critic</strong></div><span>{criticLabel}</span></div></div>}</div>
}

export function GenerateReportsPage({ onGenerated: _onGenerated }: { onGenerated: () => void }) {
  const reports = useReports()
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [runs, setRuns] = useState<RunSummary[]>([])
  const [open, setOpen] = useState(false)
  const [datasetId, setDatasetId] = useState('')
  const [range, setRange] = useState<DatasetRange | null>(null)
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [criticism, setCriticism] = useState(true)
  const [activeRun, setActiveRun] = useState<string | null>(null)
  const [showProgress, setShowProgress] = useState(false)
  const [events, setEvents] = useState<PipelineEvent[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => { reports.listDatasets().then(setDatasets).catch((e) => setError(e.message)); reports.listRuns().then(setRuns).catch(() => undefined) }, [reports])
  useEffect(() => {
    if (!datasetId) { setRange(null); return }
    reports.getDatasetRange(datasetId).then((value) => { setRange(value); setStartDate(value.start_date); setEndDate(value.end_date) }).catch((e) => setError(e.message))
  }, [datasetId, reports])
  useEffect(() => {
    if (!activeRun) return
    let cancelled = false
    let timer: number
    const poll = async () => { try { const next = await reports.getEvents(activeRun); if (!cancelled) { setEvents(next); const failure = next.find((event) => event.event === 'analysis failed'); if (failure) { window.clearInterval(timer); setError(String(failure.error || 'The analysis failed')); window.dispatchEvent(new Event('iqana:report-finished')); return } if (next.some((event) => event.event === 'analysis finished')) { window.clearInterval(timer); window.dispatchEvent(new Event('iqana:report-finished')) } } } catch { /* the run may not have written its first event yet */ } }
    timer = window.setInterval(poll, 1500)
    poll()
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [activeRun, reports])

  const selected = useMemo(() => datasets.find((item) => item.id === datasetId), [datasets, datasetId])
  const completed = events.some((event) => event.event === 'analysis finished')
  const failed = events.some((event) => event.event === 'analysis failed')

  const generate = async () => {
    if (!datasetId) return
    const runId = `${new Date().toISOString().replace(/[-:.TZ]/g, '').slice(0, 15)}-${crypto.randomUUID().slice(0, 6)}`
    setError(null); setEvents([]); setActiveRun(runId); setShowProgress(true); setOpen(true)
    try { await reports.startRun(runId, { dataset_id: datasetId, start_date: startDate, end_date: endDate, criticism }); setRuns(await reports.listRuns()) } catch (e) { setError(e instanceof Error ? e.message : 'Error iniciant l’anàlisi') }
  }

  return <>
    <div className="generate-page-heading"><div><h2>Generate a report</h2><p>Choose the source, candle range and whether the critic should review the agents.</p></div><div className="generate-page-actions">{activeRun && <button className="icon-button" onClick={() => { setShowProgress(true); setOpen(true) }} aria-label="View report progress" title="View latest report"><Info size={17} /></button>}<button className="primary-button" onClick={() => { setShowProgress(false); setOpen(true) }}><Play size={15} /> Configure report</button></div></div>
    {error && <div className="error-box">{error}</div>}
    {open && <div className="modal-backdrop" role="presentation"><section className={`report-modal ${showProgress && activeRun ? 'report-modal-progress' : ''}`} role="dialog" aria-modal="true" aria-labelledby="new-report-title"><div className="modal-header"><div><div className="eyebrow">{showProgress && activeRun ? 'REPORT PIPELINE' : 'CONFIGURE ANALYSIS'}</div><h2 id="new-report-title">{showProgress && activeRun ? 'Generating report' : 'New report'}</h2></div><button className="icon-button" onClick={() => setOpen(false)} aria-label="Close"><X size={18} /></button></div>{showProgress && activeRun ? <><div className="progress-heading modal-progress-heading"><div><div className="eyebrow">RUN {activeRun}</div><h3>{selected?.name || datasetId}</h3></div><span className={failed ? 'failure' : completed ? 'success' : ''}>{failed ? 'Failed' : completed ? 'Completed' : 'Running'}</span></div><PipelineDiagram events={events} criticism={criticism} completed={completed} failed={failed} /><div className="progress-events">{events.slice(-5).map((event, index) => <div key={`${event.ts}-${index}`}><span>{event.event}</span><small>{event.ts ? new Date(event.ts).toLocaleTimeString() : ''}</small></div>)}</div>{error && <div className="error-box">{error}</div>}{(completed || failed) && <button className="secondary-button modal-close-button" onClick={() => setOpen(false)}>Close</button>}</> : <><label>Dataset<select value={datasetId} onChange={(event) => setDatasetId(event.target.value)}><option value="">Select a dataset</option>{datasets.map((dataset) => <option value={dataset.id} key={dataset.id}>{dataset.name}</option>)}</select></label>{range && <div className="range-note">Available candles: {range.start_date} → {range.end_date} ({range.count.toLocaleString()} days)</div>}<div className="date-fields"><label>From<input type="date" min={range?.start_date} max={range?.end_date} value={startDate} onChange={(event) => setStartDate(range ? clampDate(event.target.value, range.start_date, range.end_date) : event.target.value)} /></label><label>To<input type="date" min={range?.start_date} max={range?.end_date} value={endDate} onChange={(event) => setEndDate(range ? clampDate(event.target.value, range.start_date, range.end_date) : event.target.value)} /></label></div><label className="toggle-row"><input type="checkbox" checked={criticism} onChange={(event) => setCriticism(event.target.checked)} /><span>Enable critic review</span></label><button className="primary-button modal-submit" disabled={!datasetId || !range || !startDate || !endDate} onClick={generate}><Play size={15} /> Generate report</button></>}</section></div>}
  </>
}
