import { useEffect, useState } from 'react'
import { formatDistanceToNow } from 'date-fns'
import { Activity, MessageSquare, RefreshCw } from 'lucide-react'
import { useStore } from '../store'
import clsx from 'clsx'

export default function MonitorPage() {
  const { runs, activeRun, runLogs, messages, fetchRuns, fetchRun, fetchMessages } = useStore()
  const [tab, setTab] = useState('runs')

  useEffect(() => { fetchRuns(); fetchMessages() }, [])

  const handleSelectRun = async (run) => {
    await fetchRun(run.id)
    await fetchMessages(run.id)
  }

  return (
    <div className="flex h-full">
      {/* Run list */}
      <div className="w-72 bg-panel border-r border-border flex flex-col">
        <div className="p-4 border-b border-border flex items-center justify-between">
          <h2 className="font-medium">Run History</h2>
          <button className="btn-ghost p-1" onClick={() => fetchRuns()}><RefreshCw size={14} /></button>
        </div>
        <div className="flex-1 overflow-y-auto">
          {runs.map(run => (
            <button key={run.id}
              className={clsx('w-full text-left px-4 py-3 border-b border-border hover:bg-border/40 transition-colors',
                activeRun?.id === run.id && 'bg-border/60')}
              onClick={() => handleSelectRun(run)}>
              <div className="flex items-center justify-between mb-1">
                <span className={clsx('px-1.5 py-0.5 rounded text-xs', {
                  'bg-indigo-900 text-indigo-300': run.status === 'running',
                  'bg-emerald-900 text-emerald-300': run.status === 'success',
                  'bg-red-900 text-red-300': run.status === 'failed',
                  'bg-slate-800 text-slate-400': run.status === 'pending',
                })}>
                  {run.status}
                </span>
                <span className="text-xs text-muted">{formatDistanceToNow(new Date(run.created_at), { addSuffix: true })}</span>
              </div>
              <p className="text-xs text-muted truncate font-mono">{run.id.slice(0, 16)}...</p>
              {run.total_tokens > 0 && (
                <p className="text-xs text-slate-600 mt-1">{run.total_tokens.toLocaleString()} tokens · ${run.total_cost_usd?.toFixed(4)}</p>
              )}
            </button>
          ))}
          {runs.length === 0 && <p className="text-muted text-sm text-center py-8">No runs yet</p>}
        </div>
      </div>

      {/* Detail pane */}
      <div className="flex-1 flex flex-col">
        {!activeRun ? (
          <div className="flex-1 flex items-center justify-center text-muted flex-col gap-3">
            <Activity size={40} className="text-border" />
            <p>Select a run to view details</p>
          </div>
        ) : (
          <>
            <div className="p-4 border-b border-border flex items-center gap-3">
              <div>
                <div className="font-medium text-sm font-mono">{activeRun.id}</div>
                <div className="text-xs text-muted mt-0.5">
                  {activeRun.total_tokens.toLocaleString()} tokens · ${activeRun.total_cost_usd?.toFixed(4)} · {activeRun.status}
                </div>
              </div>
            </div>

            <div className="flex border-b border-border">
              {['logs', 'messages', 'output'].map(t => (
                <button key={t} onClick={() => setTab(t)}
                  className={clsx('px-5 py-3 text-sm capitalize border-b-2 transition-colors', tab === t
                    ? 'border-accent text-white' : 'border-transparent text-muted hover:text-slate-300')}>
                  {t}
                </button>
              ))}
            </div>

            <div className="flex-1 overflow-y-auto p-4">
              {tab === 'logs' && (
                <div className="font-mono text-xs space-y-1">
                  {runLogs.map(log => (
                    <div key={log.id} className={clsx('flex gap-3', {
                      'text-slate-400': log.level === 'info',
                      'text-amber-400': log.level === 'warning',
                      'text-red-400': log.level === 'error',
                      'text-violet-400': log.level === 'tool_call',
                      'text-emerald-400': log.level === 'agent_msg',
                    })}>
                      <span className="text-slate-600 flex-shrink-0">{new Date(log.created_at).toLocaleTimeString('en', { hour12: false })}</span>
                      <span className="break-all">{log.message}</span>
                    </div>
                  ))}
                  {runLogs.length === 0 && <p className="text-muted text-center py-8">No logs</p>}
                </div>
              )}

              {tab === 'messages' && (
                <div className="space-y-3">
                  {messages.map(msg => (
                    <div key={msg.id} className="bg-surface border border-border rounded-lg p-3">
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2 text-xs">
                          <MessageSquare size={12} className="text-accent" />
                          <span className="text-muted">{msg.from_agent_id?.slice(0, 8) || 'system'}</span>
                          <span className="text-slate-600">→</span>
                          <span className="text-muted">{msg.to_agent_id?.slice(0, 8)}</span>
                        </div>
                        <span className={clsx('px-1.5 py-0.5 rounded text-xs', {
                          'bg-amber-900/40 text-amber-400': msg.status === 'pending',
                          'bg-blue-900/40 text-blue-400': msg.status === 'delivered',
                          'bg-emerald-900/40 text-emerald-400': msg.status === 'acked',
                          'bg-red-900/40 text-red-400': msg.status === 'failed',
                        })}>
                          {msg.status}
                        </span>
                      </div>
                      <p className="text-sm text-slate-300 break-all">{msg.content.slice(0, 300)}</p>
                    </div>
                  ))}
                  {messages.length === 0 && <p className="text-muted text-center py-8">No inter-agent messages</p>}
                </div>
              )}

              {tab === 'output' && (
                <div className="prose prose-invert prose-sm max-w-none">
                  <pre className="bg-surface border border-border rounded-lg p-4 text-xs whitespace-pre-wrap break-all">
                    {JSON.stringify(activeRun.output_data, null, 2) || 'No output yet'}
                  </pre>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
