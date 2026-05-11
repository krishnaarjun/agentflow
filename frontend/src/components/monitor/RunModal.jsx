import { useState, useEffect, useRef } from 'react'
import { X, Play, Loader } from 'lucide-react'
import { connectRunWS } from '../../lib/api'
import { useStore } from '../../store'
import clsx from 'clsx'

export default function RunModal({ workflow, onRun, activeRunId, onClose }) {
  const [task, setTask] = useState('')
  const [logs, setLogs] = useState([])
  const [status, setStatus] = useState(null)
  const [running, setRunning] = useState(false)
  const wsRef = useRef(null)
  const logsEndRef = useRef(null)

  useEffect(() => {
    if (!activeRunId) return
    setRunning(true)
    setStatus('running')

    wsRef.current = connectRunWS(activeRunId, (event) => {
      if (event.event === 'log') {
        setLogs(l => [...l, event.data])
        logsEndRef.current?.scrollIntoView({ behavior: 'smooth' })
      } else if (event.event === 'status') {
        setStatus(event.data.status)
        if (event.data.status !== 'running') setRunning(false)
      }
    })

    return () => wsRef.current?.close()
  }, [activeRunId])

  const handleRun = async () => {
    if (!task) return
    setLogs([])
    setStatus(null)
    await onRun({ task })
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-panel border border-border rounded-xl w-full max-w-2xl flex flex-col" style={{ maxHeight: '85vh' }}>
        <div className="flex items-center justify-between p-5 border-b border-border">
          <h2 className="font-semibold">Run: {workflow?.name}</h2>
          <button onClick={onClose} className="btn-ghost p-1"><X size={18} /></button>
        </div>

        <div className="p-5 border-b border-border">
          <label className="text-xs text-slate-400 mb-1 block">Task / Input</label>
          <textarea
            className="input h-20 resize-none"
            value={task}
            onChange={e => setTask(e.target.value)}
            placeholder="Describe what you want the workflow to accomplish..."
            disabled={running}
          />
          <div className="flex items-center justify-between mt-3">
            <div className="flex items-center gap-2">
              {status && (
                <span className={clsx('px-2 py-0.5 rounded text-xs font-medium', {
                  'bg-indigo-900 text-indigo-300': status === 'running',
                  'bg-emerald-900 text-emerald-300': status === 'success',
                  'bg-red-900 text-red-300': status === 'failed',
                })}>
                  {status}
                </span>
              )}
              {running && <Loader size={14} className="text-accent animate-spin" />}
            </div>
            <button className="btn-primary flex items-center gap-2" onClick={handleRun} disabled={running || !task}>
              <Play size={14} /> {running ? 'Running...' : 'Run Workflow'}
            </button>
          </div>
        </div>

        {/* Live logs */}
        <div className="flex-1 overflow-y-auto p-4 font-mono text-xs space-y-1">
          {logs.length === 0 && !running && (
            <p className="text-muted text-center py-8">Logs will appear here when the workflow runs</p>
          )}
          {logs.map((log, i) => (
            <LogLine key={i} log={log} />
          ))}
          <div ref={logsEndRef} />
        </div>
      </div>
    </div>
  )
}

function LogLine({ log }) {
  const levelClass = {
    info: 'text-slate-400',
    warning: 'text-amber-400',
    error: 'text-red-400',
    tool_call: 'text-violet-400',
    agent_msg: 'text-emerald-400',
  }[log.level || 'info'] || 'text-slate-400'

  return (
    <div className={clsx('flex gap-2', levelClass)}>
      <span className="text-slate-600 flex-shrink-0">
        {new Date().toLocaleTimeString('en', { hour12: false })}
      </span>
      <span className="break-all">{log.message}</span>
      {log.tool && (
        <span className="text-violet-600 ml-auto flex-shrink-0">[{log.tool}]</span>
      )}
    </div>
  )
}
