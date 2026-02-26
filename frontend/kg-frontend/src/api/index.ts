import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

// ── Projects ──
export const getProjects = () => api.get('/projects')
export const createProject = (data: any) => api.post('/projects', data)
export const getProject = (id: string) => api.get(`/projects/${id}`)
export const updateProject = (id: string, data: any) => api.put(`/projects/${id}`, data)
export const deleteProject = (id: string) => api.delete(`/projects/${id}`)

// ── Upload ──
export const uploadFile = (projectId: string, formData: FormData) =>
  api.post(`/projects/${projectId}/upload`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })

export const getUploads = (projectId: string) =>
  api.get(`/projects/${projectId}/uploads`)

// ── Graph ──
export const getGraph = (projectId: string) =>
  api.get(`/projects/${projectId}/graph`)

export const clearGraph = (projectId: string) =>
  api.post(`/projects/${projectId}/graph/clear`)

// ── Stats ──
export const getStats = (projectId: string) =>
  api.get(`/projects/${projectId}/stats`)

// ── Health ──
export const getHealth = () => api.get('/health')

export default api
