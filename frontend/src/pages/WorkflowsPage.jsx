import { useCallback, useEffect, useState } from 'react'
import ReactFlow, {
  Background, Controls, MiniMap,
  addEdge, useNodesState, useEdgesState,
  MarkerType,
} from 'reactflow'
import { Play, Save, LayoutTemplate, ChevronRight } from 'lucide-react'
import { useStore } from '../store'
import AgentNode from '../components/workflows/AgentNode'
import RunModal from '../components/monitor/RunModal'
import api from '../lib/api'

const nodeTypes = { agent: AgentNode }

const edgeStyle = {
  style: { stroke: '#6366f1', strokeWidth: 2 },
  markerEnd: { type: MarkerType.ArrowClosed, color: '#6366f1' },
  animated: true,
}

export default function WorkflowsPage() {
  const { agents, workflows, templates, fetchAgents, fetchWorkflows, fetchTemplates, createWorkflow, triggerRun } = useStore()
  const [nodes, setNodes, onNodesChange] = useNodesState([])
  const [edges, setEdges, onEdgesChange] = useEdgesState([])
  const [workflowName, setWorkflowName] = useState('Untitled Workflow')
  const [selectedWf, setSelectedWf] = useState(null)
  const [showRunModal, setShowRunModal] = useState(false)
  const [activeRunId, setActiveRunId] = useState(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    fetchAgents(); fetchWorkflows(); fetchTemplates()
  }, [])

  const onConnect = useCallback((params) => {
    setEdges(eds => addEdge({ ...params, ...edgeStyle, id: `e${Date.now()}` }, eds))
  }, [])

  const addAgentNode = (agent) => {
    const id = `node_${Date.now()}`
    setNodes(ns => [...ns, {
      id,
      type: 'agent',
      position: { x: 100 + ns.length * 220, y: 200 },
      data: { agent, label: agent.name },
    }])
  }

  const loadGraphIntoCanvas = (spec, agentsList, name) => {
    const agentsById = Object.fromEntries(agentsList.map(a => [a.id, a]))
    const rfNodes = spec.nodes
      .filter(n => n.type === 'agent')
      .map((n, i) => ({
        id: n.id,
        type: 'agent',
        position: n.position || { x: 100 + i * 240, y: 200 },
        data: {
          agent: agentsById[n.agent_id] || { name: n.label, tools: [], ...n.data },
          label: n.label,
        },
      }))
    const rfEdges = spec.edges
      .filter(e => {
        const srcType = spec.nodes.find(n => n.id === e.source)?.type
        const tgtType = spec.nodes.find(n => n.id === e.target)?.type
        return srcType === 'agent' && tgtType === 'agent'
      })
      .map(e => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: e.label,
        ...edgeStyle,
      }))
    setNodes(rfNodes)
    setEdges(rfEdges)
    setWorkflowName(name)
  }

  const loadTemplate = (tmpl) => {
    loadGraphIntoCanvas(tmpl.graph_spec, agents, tmpl.name)
    setSelectedWf(tmpl)
  }

  const loadSavedWorkflow = async (wf) => {
    setSelectedWf(wf)
    setWorkflowName(wf.name)
    // fetch fresh copy to get latest graph_spec
    try {
      const { data } = await api.get(`/workflows/${wf.id}`)
      loadGraphIntoCanvas(data.graph_spec, agents, data.name)
    } catch {
      loadGraphIntoCanvas(wf.graph_spec, agents, wf.name)
    }
  }

  const buildGraphSpec = () => {
    const specNodes = [
      { id: 'start', type: 'start', label: 'Start', position: { x: 340, y: 40 } },
      ...nodes.map(n => ({
        id: n.id,
        type: 'agent',
        label: n.data.label,
        agent_id: n.data.agent?.id || null,
        position: n.position,
        data: n.data,
      })),
      { id: 'end', type: 'end', label: 'End', position: { x: 340, y: 500 } },
    ]
    const specEdges = [
      { id: 'e_start', source: 'start', target: nodes[0]?.id || 'end' },
      ...edges.map(e => ({ id: e.id, source: e.source, target: e.target, label: e.label })),
      ...(nodes.length > 0 ? [{ id: 'e_end', source: nodes[nodes.length - 1].id, target: 'end' }] : []),
    ]
    return { nodes: specNodes, edges: specEdges }
  }

  const handleSave = async () => {
    if (nodes.length === 0) return
    setSaving(true)
    try {
      const wf = await createWorkflow({ name: workflowName, graph_spec: buildGraphSpec() })
      setSelectedWf(wf)
      fetchWorkflows()
    } finally { setSaving(false) }
  }

  const handleRun = async (inputData) => {
    const wfId = selectedWf?.id
    if (!wfId) return
    const { run_id } = await triggerRun(wfId, inputData)
    setActiveRunId(run_id)
  }

  return (
    <div className="flex h-full">
      {/* Left sidebar */}
      <div className="w-64 bg-panel border-r border-border flex flex-col">
        <div className="p-4 border-b border-border">
          <p className="text-xs uppercase tracking-wider text-muted mb-3">Drag Agents</p>
          <div className="space-y-1.5">
            {agents.map(a => (
              <button key={a.id}
                className="w-full text-left px-3 py-2 rounded-lg border border-border hover:border-accent/50 hover:bg-accent/5 text-sm transition-colors flex items-center gap-2"
                onClick={() => addAgentNode(a)}>
                <span className="w-2 h-2 rounded-full bg-accent flex-shrink-0" />
                <span className="truncate">{a.name}</span>
              </button>
            ))}
            {agents.length === 0 && <p className="text-xs text-muted">Create agents first</p>}
          </div>
        </div>

        <div className="p-4 border-b border-border">
          <p className="text-xs uppercase tracking-wider text-muted mb-3">Templates</p>
          <div className="space-y-1.5">
            {templates.map(t => (
              <button key={t.id}
                className="w-full text-left px-3 py-2 rounded-lg border border-border hover:border-amber-500/50 hover:bg-amber-500/5 text-sm transition-colors flex items-center gap-2"
                onClick={() => loadTemplate(t)}>
                <LayoutTemplate size={12} className="text-amber-400 flex-shrink-0" />
                <span className="truncate">{t.name}</span>
              </button>
            ))}
          </div>
        </div>

        <div className="p-4 flex-1 overflow-y-auto">
          <p className="text-xs uppercase tracking-wider text-muted mb-3">Saved</p>
          <div className="space-y-1.5">
            {workflows.filter(w => !w.is_template).map(w => (
              <button key={w.id}
                className={`w-full text-left px-3 py-2 rounded-lg border text-sm transition-colors flex items-center justify-between
                  ${selectedWf?.id === w.id ? 'border-accent bg-accent/10' : 'border-border hover:border-slate-600'}`}
                onClick={() => loadSavedWorkflow(w)}>
                <span className="truncate">{w.name}</span>
                <ChevronRight size={12} className="text-muted flex-shrink-0" />
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Canvas */}
      <div className="flex-1 flex flex-col">
        <div className="h-14 bg-panel border-b border-border flex items-center px-4 gap-3">
          <input
            className="input flex-1 max-w-xs h-8 text-sm"
            value={workflowName}
            onChange={e => setWorkflowName(e.target.value)}
          />
          <div className="flex-1" />
          <button className="btn-ghost flex items-center gap-2 text-sm" onClick={handleSave} disabled={saving}>
            <Save size={15} />{saving ? 'Saving...' : 'Save'}
          </button>
          <button
            className={`btn-primary flex items-center gap-2 text-sm ${!selectedWf ? 'opacity-50 cursor-not-allowed' : ''}`}
            onClick={() => setShowRunModal(true)} disabled={!selectedWf}>
            <Play size={15} /> Run
          </button>
        </div>

        {nodes.length === 0 ? (
          <div className="flex-1 flex items-center justify-center text-muted flex-col gap-3">
            <p className="text-lg font-medium text-slate-600">Click agents or templates to start building</p>
            <p className="text-sm">Then connect nodes by dragging from the handles</p>
          </div>
        ) : (
          <div className="flex-1">
            <ReactFlow
              nodes={nodes} edges={edges}
              onNodesChange={onNodesChange} onEdgesChange={onEdgesChange}
              onConnect={onConnect} nodeTypes={nodeTypes}
              fitView
            >
              <Background color="#1e2535" gap={24} />
              <Controls />
              <MiniMap nodeColor="#6366f1" maskColor="rgba(15,17,23,0.8)" />
            </ReactFlow>
          </div>
        )}
      </div>

      {showRunModal && (
        <RunModal
          workflow={selectedWf}
          onRun={handleRun}
          activeRunId={activeRunId}
          onClose={() => { setShowRunModal(false); setActiveRunId(null) }}
        />
      )}
    </div>
  )
}
