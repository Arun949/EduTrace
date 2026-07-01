import axios from 'axios'

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

const client = axios.create({ baseURL: API_BASE })

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('edutrace_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

client.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('edutrace_token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export const api = {
  // Auth
  register: (data) => client.post('/auth/register', data),
  verifyCode: (code) => client.get(`/auth/verify-code/${code}`),
  login: (email, password) => {
    const form = new URLSearchParams()
    form.append('username', email)
    form.append('password', password)
    return client.post('/auth/token', form, { headers: { 'Content-Type': 'application/x-www-form-urlencoded' } })
  },
  me: () => client.get('/auth/me'),

  // Dashboard
  listClasses: () => client.get('/dashboard/classes'),
  createClass: (data) => client.post('/dashboard/classes', data),
  addStudent: (classId, data) => client.post(`/dashboard/classes/${classId}/students`, data),
  classHeatmap: (classId) => client.get(`/dashboard/classes/${classId}/heatmap`),
  classClusters: (classId) => client.get(`/dashboard/classes/${classId}/clusters`),
  studentDetail: (studentId) => client.get(`/dashboard/students/${studentId}`),
  resendInvite: (studentId) => client.post(`/dashboard/students/${studentId}/resend-invite`),
  assignGroupExercises: (classId, clusterId) =>
    client.post(`/dashboard/classes/${classId}/clusters/${clusterId}/assign-exercises`),
  updateIntervention: (studentId, interventionId, data) =>
    client.post(`/dashboard/students/${studentId}/interventions/${interventionId}`, data),
  requestReport: (studentId, teacherNotes) =>
    client.post(`/dashboard/students/${studentId}/reports/generate`, null, { params: { teacher_notes: teacherNotes } }),

  // Assignments
  listAssignments: (classId) => client.get('/assignments', { params: { class_id: classId } }),
  createAssignment: (data) => client.post('/assignments', data),
  parsePdf: (file) => {
    const form = new FormData()
    form.append('file', file)
    return client.post('/assignments/parse-pdf', form, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  submitResponses: (assignmentId, data) => client.post(`/assignments/${assignmentId}/responses`, data),
  getAssignmentQuestions: (assignmentId) => client.get(`/assignments/${assignmentId}/questions`),
  getReviewItems: (assignmentId) => client.get(`/assignments/${assignmentId}/review`),
  correctTag: (questionId, conceptNodeId) =>
    client.patch(`/assignments/questions/${questionId}`, { concept_node_id: conceptNodeId }),

  // Reports
  listReports: (classId) => client.get('/reports', { params: { class_id: classId } }),
  getReport: (reportId) => client.get(`/reports/${reportId}`),
  downloadReportPdf: (reportId) => client.get(`/reports/${reportId}/pdf`, { responseType: 'blob' }),
  approveReport: (reportId, teacherNotes) => client.patch(`/reports/${reportId}/approve`, { teacher_notes: teacherNotes }),
  parentReports: () => client.get('/reports/parent/my'),
  linkStudent: (studentCode) => client.post('/reports/parent/link', null, { params: { student_code: studentCode } }),

  // Chat
  chat: (question, classId) => client.post('/chat', { question, class_id: classId }),

  // Graph
  getConcepts: () => client.get('/graph/concepts'),
}

export default client
