import axios from 'axios'

const API = axios.create({ baseURL: '' })

export async function fetchDemo(zone = 'Gate 2') {
  const { data } = await API.post(`/api/analyze/demo?zone=${encodeURIComponent(zone)}`)
  return data
}

export async function analyzeImage(file, zone = 'Gate 2') {
  const form = new FormData()
  form.append('file', file)
  const { data } = await API.post(`/api/analyze?zone=${encodeURIComponent(zone)}`, form, {
    timeout: 120000,
  })
  return data
}

export async function analyzeBlob(blob, zone = 'Gate 2', filename = 'frame.jpg') {
  const file = new File([blob], filename, { type: blob.type || 'image/jpeg' })
  return analyzeImage(file, zone)
}

export async function queryRAG(q) {
  const { data } = await API.get('/api/rag/query', { params: { q } })
  return data
}

export async function fetchZones() {
  const { data } = await API.get('/api/zones')
  return data
}
