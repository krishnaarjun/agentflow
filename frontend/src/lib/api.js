import axios from 'axios'

const BACKEND = 'http://127.0.0.1:8000'

const api = axios.create({ baseURL: `${BACKEND}/api` })
export default api

export function connectRunWS(runId, onEvent) {
  const ws = new WebSocket(`ws://127.0.0.1:8000/ws/${runId}`)
  ws.onmessage = (e) => {
    try { onEvent(JSON.parse(e.data)) } catch {}
  }
  ws.onerror = (e) => console.error('WS error', e)
  return ws
}
