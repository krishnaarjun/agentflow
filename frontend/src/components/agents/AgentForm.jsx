import { useState, useEffect } from 'react'
import { X, Plus, Trash2 } from 'lucide-react'
import { useStore } from '../../store'

const AVAILABLE_TOOLS = [
  { id: 'web_search', label: 'Web Search', desc: 'Search the web via Tavily' },
  { id: 'http_request', label: 'HTTP Request', desc: 'Call external APIs' },
  { id: 'python_repl', label: 'Python REPL', desc: 'Execute Python code' },
  { id: 'delegate_to_agent', label: 'Delegate to Agent', desc: 'Sub-task another agent' },
  { id: 'send_telegram', label: 'Send Telegram', desc: 'Send Telegram messages' },
]

const MODELS = [
  'gpt-4o-mini', 'gpt-4o', 'gpt-4-turbo',
  'claude-3-5-haiku-20241022', 'claude-3-5-sonnet-20241022', 'claude-sonnet-4-5',
]

const DEFAULT_FORM = {
  name: '', role: '', system_prompt: '', model: 'gpt-4o-mini',
  tools: [], memory_enabled: true, max_iterations: 10, temperature: 0.7,
  schedule_cron: '', schedule_enabled: false,
  telegram_enabled: false, telegram_chat_id: '',
  max_tokens_per_run: 4000, forbidden_topics: [], interaction_rules: {},
  skills: [],
}

export default function AgentForm({ agent, onClose }) {
  const { createAgent, updateAgent } = useStore()
  const [form, setForm] = useState(agent ? {
    ...DEFAULT_FORM,
    ...agent,
    tools: agent.tools || [],
    forbidden_topics: agent.forbidden_topics || [],
    skills: agent.skills || [],
    interaction_rules: agent.interaction_rules || {},
    schedule_cron: agent.schedule_cron || '',
    telegram_chat_id: agent.telegram_chat_id || '',
  } : DEFAULT_FORM)

  useEffect(() => {
    if (agent) {
      setForm({
        ...DEFAULT_FORM,
        ...agent,
        tools: agent.tools || [],
        forbidden_topics: agent.forbidden_topics || [],
        skills: agent.skills || [],
        interaction_rules: agent.interaction_rules || {},
        schedule_cron: agent.schedule_cron || '',
        telegram_chat_id: agent.telegram_chat_id || '',
      })
    }
  }, [agent?.id])
  const [saving, setSaving] = useState(false)
  const [forbiddenInput, setForbiddenInput] = useState('')
  const [skillInput, setSkillInput] = useState('')

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  const toggleTool = (toolId) => {
    set('tools', (form.tools || []).includes(toolId)
      ? (form.tools || []).filter(t => t !== toolId)
      : [...form.tools, toolId]
    )
  }

  const handleSubmit = async () => {
    if (!form.name || !form.role || !form.system_prompt) return
    setSaving(true)
    try {
      if (agent) await updateAgent(agent.id, form)
      else await createAgent(form)
      onClose()
    } finally { setSaving(false) }
  }

  return (
    <div className="fixed inset-0 bg-black/70 flex items-center justify-center z-50 p-4">
      <div className="bg-panel border border-border rounded-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
        <div className="flex items-center justify-between p-5 border-b border-border sticky top-0 bg-panel">
          <h2 className="font-semibold text-lg">{agent ? 'Edit Agent' : 'New Agent'}</h2>
          <button onClick={onClose} className="btn-ghost p-1"><X size={18} /></button>
        </div>

        <div className="p-5 space-y-5">
          {/* Identity */}
          <Section title="Identity">
            <Field label="Name">
              <input className="input" value={form.name} onChange={e => set('name', e.target.value)} placeholder="e.g. Research Specialist" />
            </Field>
            <Field label="Role">
              <input className="input" value={form.role} onChange={e => set('role', e.target.value)} placeholder="e.g. Gathers web information and summarizes findings" />
            </Field>
            <Field label="System Prompt">
              <textarea className="input h-28 resize-none font-mono text-xs" value={form.system_prompt} onChange={e => set('system_prompt', e.target.value)} placeholder="You are a..." />
            </Field>
          </Section>

          {/* Model */}
          <Section title="Model">
            <div className="grid grid-cols-2 gap-3">
              <Field label="Model">
                <select className="input" value={form.model} onChange={e => set('model', e.target.value)}>
                  {MODELS.map(m => <option key={m}>{m}</option>)}
                </select>
              </Field>
              <Field label={`Temperature: ${form.temperature}`}>
                <input type="range" min="0" max="1" step="0.05" value={form.temperature}
                  onChange={e => set('temperature', parseFloat(e.target.value))}
                  className="w-full accent-accent mt-2" />
              </Field>
              <Field label="Max Iterations">
                <input type="number" className="input" min={1} max={50} value={form.max_iterations} onChange={e => set('max_iterations', +e.target.value)} />
              </Field>
              <Field label="Max Tokens / Run">
                <input type="number" className="input" min={100} max={32000} value={form.max_tokens_per_run} onChange={e => set('max_tokens_per_run', +e.target.value)} />
              </Field>
            </div>
          </Section>

          {/* Tools */}
          <Section title="Tools">
            <div className="grid grid-cols-2 gap-2">
              {AVAILABLE_TOOLS.map(t => (
                <label key={t.id} className={`flex items-start gap-3 p-3 rounded-lg border cursor-pointer transition-colors ${(form.tools || []).includes(t.id) ? 'border-accent bg-accent/10' : 'border-border hover:border-slate-600'}`}>
                  <input type="checkbox" checked={(form.tools || []).includes(t.id)} onChange={() => toggleTool(t.id)} className="mt-0.5 accent-accent" />
                  <div>
                    <div className="text-sm font-medium">{t.label}</div>
                    <div className="text-xs text-muted">{t.desc}</div>
                  </div>
                </label>
              ))}
            </div>
          </Section>

          {/* Memory & Schedule */}
          <Section title="Memory & Scheduling">
            <div className="flex items-center gap-3 mb-3">
              <Toggle checked={form.memory_enabled} onChange={v => set('memory_enabled', v)} />
              <span className="text-sm">Persistent memory enabled</span>
            </div>
            <div className="flex items-center gap-3 mb-3">
              <Toggle checked={form.schedule_enabled} onChange={v => set('schedule_enabled', v)} />
              <span className="text-sm">Schedule enabled</span>
            </div>
            {form.schedule_enabled && (
              <Field label="Cron expression (UTC)">
                <input className="input font-mono" value={form.schedule_cron} onChange={e => set('schedule_cron', e.target.value)} placeholder="0 9 * * 1-5" />
              </Field>
            )}
          </Section>

          {/* Telegram */}
          <Section title="Telegram Channel">
            <div className="flex items-center gap-3 mb-3">
              <Toggle checked={form.telegram_enabled} onChange={v => set('telegram_enabled', v)} />
              <span className="text-sm">Enable Telegram</span>
            </div>
            {form.telegram_enabled && (
              <Field label="Allowed Chat ID (optional — leave empty for any)">
                <input className="input font-mono" value={form.telegram_chat_id} onChange={e => set('telegram_chat_id', e.target.value)} placeholder="123456789" />
              </Field>
            )}
          </Section>

          {/* Guardrails */}
          <Section title="Guardrails">
            <Field label="Forbidden topics">
              <div className="flex gap-2 mb-2">
                <input className="input flex-1" value={forbiddenInput} onChange={e => setForbiddenInput(e.target.value)}
                  placeholder="e.g. politics" onKeyDown={e => { if (e.key === 'Enter') { set('forbidden_topics', [...form.forbidden_topics, forbiddenInput]); setForbiddenInput('') } }} />
                <button className="btn-primary px-3" onClick={() => { if (forbiddenInput) { set('forbidden_topics', [...form.forbidden_topics, forbiddenInput]); setForbiddenInput('') } }}>
                  <Plus size={14} />
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {form.forbidden_topics.map(t => (
                  <span key={t} className="flex items-center gap-1 px-2 py-0.5 bg-red-900/30 border border-red-800/50 rounded text-xs text-red-400">
                    {t}
                    <button onClick={() => set('forbidden_topics', form.forbidden_topics.filter(x => x !== t))}><X size={10} /></button>
                  </span>
                ))}
              </div>
            </Field>
          </Section>

          {/* Skills */}
          <Section title="Skills">
            <div className="flex gap-2 mb-2">
              <input className="input flex-1" value={skillInput} onChange={e => setSkillInput(e.target.value)}
                placeholder="e.g. financial-analysis" onKeyDown={e => { if (e.key === 'Enter') { set('skills', [...form.skills, skillInput]); setSkillInput('') } }} />
              <button className="btn-primary px-3" onClick={() => { if (skillInput) { set('skills', [...form.skills, skillInput]); setSkillInput('') } }}>
                <Plus size={14} />
              </button>
            </div>
            <div className="flex flex-wrap gap-2">
              {form.skills.map(s => (
                <span key={s} className="flex items-center gap-1 px-2 py-0.5 bg-accent/20 border border-accent/40 rounded text-xs text-indigo-300">
                  {s}
                  <button onClick={() => set('skills', form.skills.filter(x => x !== s))}><X size={10} /></button>
                </span>
              ))}
            </div>
          </Section>
        </div>

        <div className="flex justify-end gap-3 p-5 border-t border-border sticky bottom-0 bg-panel">
          <button className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary" onClick={handleSubmit} disabled={saving}>
            {saving ? 'Saving...' : agent ? 'Save Changes' : 'Create Agent'}
          </button>
        </div>
      </div>
    </div>
  )
}

function Section({ title, children }) {
  return (
    <div>
      <h3 className="text-xs uppercase tracking-wider text-muted mb-3">{title}</h3>
      <div className="space-y-3">{children}</div>
    </div>
  )
}

function Field({ label, children }) {
  return (
    <div>
      <label className="text-xs text-slate-400 mb-1 block">{label}</label>
      {children}
    </div>
  )
}

function Toggle({ checked, onChange }) {
  return (
    <button onClick={() => onChange(!checked)}
      className={`w-10 h-5 rounded-full transition-colors relative ${checked ? 'bg-accent' : 'bg-border'}`}>
      <span className={`absolute top-0.5 w-4 h-4 bg-white rounded-full transition-transform ${checked ? 'translate-x-5' : 'translate-x-0.5'}`} />
    </button>
  )
}
