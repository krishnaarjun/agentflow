import { Handle, Position } from 'reactflow'
import { Bot } from 'lucide-react'

export default function AgentNode({ data, selected }) {
  const tools = data.agent?.tools || []

  return (
    <div className={`bg-panel border-2 rounded-xl p-4 min-w-[180px] shadow-lg transition-colors
      ${selected ? 'border-accent' : 'border-border hover:border-slate-600'}`}>
      <Handle type="target" position={Position.Top} className="!bg-accent !border-accent-dim !w-3 !h-3" />

      <div className="flex items-center gap-3">
        <div className="w-8 h-8 rounded-lg bg-accent/20 border border-accent/30 flex items-center justify-center flex-shrink-0">
          <Bot size={16} className="text-accent" />
        </div>
        <div>
          <div className="font-medium text-sm">{data.label}</div>
          <div className="text-xs text-muted">{data.agent?.role || data.suggested?.suggested_role || 'Agent'}</div>
        </div>
      </div>

      {tools.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {tools.slice(0, 3).map(t => (
            <span key={t} className="px-1.5 py-0.5 bg-accent/10 border border-accent/20 rounded text-xs text-indigo-400">{t}</span>
          ))}
          {tools.length > 3 && <span className="text-xs text-muted">+{tools.length - 3}</span>}
        </div>
      )}

      <Handle type="source" position={Position.Bottom} className="!bg-accent !border-accent-dim !w-3 !h-3" />
    </div>
  )
}
