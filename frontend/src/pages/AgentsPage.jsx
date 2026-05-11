import { useEffect, useState } from 'react'
import { Plus, Edit2, Trash2, Bot, Zap, Brain } from 'lucide-react'
import { useStore } from '../store'
import AgentForm from '../components/agents/AgentForm'

export default function AgentsPage() {
  const { agents, agentsLoading, fetchAgents, deleteAgent } = useStore()
  const [showForm, setShowForm] = useState(false)
  const [editAgent, setEditAgent] = useState(null)

  useEffect(() => { fetchAgents() }, [])

  const handleEdit = (a) => {
    setEditAgent(a)
    setShowForm(true)
  }
  const handleNew = () => { setEditAgent(null); setShowForm(true) }
  const handleClose = () => { setShowForm(false); setEditAgent(null); fetchAgents() }

  return (
    <div className="p-6 max-w-5xl mx-auto">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl font-semibold">Agents</h1>
          <p className="text-muted text-sm mt-1">{agents.length} agent{agents.length !== 1 ? 's' : ''} configured</p>
        </div>
        <button className="btn-primary flex items-center gap-2" onClick={handleNew}>
          <Plus size={16} /> New Agent
        </button>
      </div>

      {agentsLoading && <div className="text-center py-20 text-muted">Loading...</div>}

      {!agentsLoading && agents.length === 0 && <EmptyState onNew={handleNew} />}

      <div className="grid gap-4">
        {agents.map(agent => (
          <AgentCard key={agent.id} agent={agent} onEdit={handleEdit} onDelete={() => deleteAgent(agent.id)} />
        ))}
      </div>

      {showForm && editAgent && <AgentForm key={editAgent.id} agent={editAgent} onClose={handleClose} />}
      {showForm && !editAgent && <AgentForm key="new" agent={null} onClose={handleClose} />}
    </div>
  )
}

function AgentCard({ agent, onEdit, onDelete }) {
  return (
    <div className="bg-panel border border-border rounded-xl p-5 hover:border-slate-600 transition-colors">
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-4">
          <div className="w-10 h-10 rounded-lg bg-accent/20 border border-accent/30 flex items-center justify-center flex-shrink-0">
            <Bot size={20} className="text-accent" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-medium">{agent.name}</h3>
              {agent.telegram_enabled && <span className="px-1.5 py-0.5 bg-blue-900/40 border border-blue-700/50 rounded text-xs text-blue-400">Telegram</span>}
              {agent.schedule_enabled && <span className="px-1.5 py-0.5 bg-amber-900/40 border border-amber-700/50 rounded text-xs text-amber-400">Scheduled</span>}
            </div>
            <p className="text-sm text-muted mt-0.5">{agent.role}</p>
            <p className="text-xs text-slate-600 mt-2 font-mono line-clamp-1">{agent.system_prompt}</p>
          </div>
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost p-2" onClick={() => onEdit(agent)}><Edit2 size={15} /></button>
          <button className="btn-danger p-2" onClick={() => onDelete(agent.id)}><Trash2 size={15} /></button>
        </div>
      </div>
      <div className="mt-4 pt-4 border-t border-border flex items-center gap-4 text-xs text-muted flex-wrap">
        <span className="flex items-center gap-1">
          <span className="w-2 h-2 rounded-full bg-accent/60" />
          {agent.model}
        </span>
        <span className="flex items-center gap-1">
          <Zap size={11} />
          {(agent.tools || []).join(', ') || 'no tools'}
        </span>
        <span className="flex items-center gap-1">
          <Brain size={11} />
          memory {agent.memory_enabled ? 'on' : 'off'}
        </span>
        <span>temp {agent.temperature}</span>
        <span>max {agent.max_iterations} iters</span>
        {(agent.forbidden_topics || []).length > 0 && (
          <span className="text-red-400">{agent.forbidden_topics.length} guardrail{agent.forbidden_topics.length !== 1 ? 's' : ''}</span>
        )}
      </div>
    </div>
  )
}

function EmptyState({ onNew }) {
  return (
    <div className="text-center py-24 border border-dashed border-border rounded-xl">
      <Bot size={40} className="text-muted mx-auto mb-4" />
      <h3 className="font-medium mb-2">No agents yet</h3>
      <p className="text-muted text-sm mb-6">Create your first AI agent to get started</p>
      <button className="btn-primary" onClick={onNew}>Create First Agent</button>
    </div>
  )
}
