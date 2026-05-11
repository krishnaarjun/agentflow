import { useState } from 'react'
import { Bot, GitBranch, Activity, Zap } from 'lucide-react'
import AgentsPage from './pages/AgentsPage'
import WorkflowsPage from './pages/WorkflowsPage'
import MonitorPage from './pages/MonitorPage'
import clsx from 'clsx'

const NAV = [
  { id: 'agents',    label: 'Agents',    icon: Bot },
  { id: 'workflows', label: 'Workflows', icon: GitBranch },
  { id: 'monitor',   label: 'Monitor',   icon: Activity },
]

export default function App() {
  const [tab, setTab] = useState('agents')

  return (
    <div className="flex flex-col h-screen">
      {/* Top nav */}
      <header className="h-14 bg-panel border-b border-border flex items-center px-6 gap-6 flex-shrink-0">
        <div className="flex items-center gap-2 mr-4">
          <Zap size={20} className="text-accent" />
          <span className="font-semibold tracking-tight">AgentFlow</span>
        </div>
        {NAV.map(({ id, label, icon: Icon }) => (
          <button key={id} onClick={() => setTab(id)}
            className={clsx('flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm transition-colors', tab === id
              ? 'bg-accent/20 text-accent border border-accent/30'
              : 'text-muted hover:text-slate-300 hover:bg-border/40')}>
            <Icon size={15} />
            {label}
          </button>
        ))}
        <div className="flex-1" />
        <div className="flex items-center gap-2 text-xs text-muted">
          <span className="w-1.5 h-1.5 rounded-full bg-success animate-pulse" />
          LangGraph runtime
        </div>
      </header>

      {/* Page content */}
      <main className="flex-1 overflow-hidden">
        {tab === 'agents'    && <AgentsPage />}
        {tab === 'workflows' && <WorkflowsPage />}
        {tab === 'monitor'   && <MonitorPage />}
      </main>
    </div>
  )
}
