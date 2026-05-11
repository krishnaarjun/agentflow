import { create } from 'zustand'
import api from '../lib/api'

export const useStore = create((set, get) => ({
  // Agents
  agents: [],
  agentsLoading: false,
  fetchAgents: async () => {
    set({ agentsLoading: true })
    const { data } = await api.get('/agents')
    set({ agents: data, agentsLoading: false })
  },
  createAgent: async (payload) => {
    const { data } = await api.post('/agents', payload)
    set(s => ({ agents: [data, ...s.agents] }))
    return data
  },
  updateAgent: async (id, payload) => {
    const { data } = await api.put(`/agents/${id}`, payload)
    set(s => ({ agents: s.agents.map(a => a.id === id ? data : a) }))
    return data
  },
  deleteAgent: async (id) => {
    await api.delete(`/agents/${id}`)
    set(s => ({ agents: s.agents.filter(a => a.id !== id) }))
  },

  // Workflows
  workflows: [],
  workflowsLoading: false,
  fetchWorkflows: async () => {
    set({ workflowsLoading: true })
    const { data } = await api.get('/workflows')
    set({ workflows: data, workflowsLoading: false })
  },
  createWorkflow: async (payload) => {
    const { data } = await api.post('/workflows', payload)
    set(s => ({ workflows: [data, ...s.workflows] }))
    return data
  },

  // Templates
  templates: [],
  fetchTemplates: async () => {
    const { data } = await api.get('/templates')
    set({ templates: data })
  },

  // Runs
  runs: [],
  activeRun: null,
  runLogs: [],
  fetchRuns: async (workflowId) => {
    const params = workflowId ? { workflow_id: workflowId } : {}
    const { data } = await api.get('/runs', { params })
    set({ runs: data })
  },
  fetchRun: async (runId) => {
    const { data } = await api.get(`/runs/${runId}`)
    set({ activeRun: data, runLogs: data.logs || [] })
    return data
  },
  triggerRun: async (workflowId, inputData) => {
    const { data } = await api.post(`/workflows/${workflowId}/run`, { input_data: inputData })
    return data
  },
  appendLog: (log) => set(s => ({ runLogs: [...s.runLogs, log] })),
  setActiveRun: (run) => set({ activeRun: run }),

  // Messages
  messages: [],
  fetchMessages: async (runId) => {
    const params = runId ? { run_id: runId } : {}
    const { data } = await api.get('/messages', { params })
    set({ messages: data })
  },

  // UI
  activeTab: 'agents',
  setActiveTab: (tab) => set({ activeTab: tab }),
  selectedWorkflow: null,
  setSelectedWorkflow: (wf) => set({ selectedWorkflow: wf }),
}))
