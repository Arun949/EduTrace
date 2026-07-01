/**
 * CF3 — Student detail page.
 * Shows gap profile, root causes, trend, interventions, and report generation.
 */

import { useState, useEffect } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import ReportView from '../components/ReportView'
import ChatPanel from '../components/ChatPanel'

function InviteCodeCard({ student }) {
  const [copied, setCopied] = useState(false)
  const [resending, setResending] = useState(false)
  const [resendMsg, setResendMsg] = useState('')

  const copy = () => {
    navigator.clipboard.writeText(student.student_code)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const resend = async () => {
    setResending(true)
    setResendMsg('')
    try {
      await api.resendInvite(student.id)
      setResendMsg('Invite sent!')
    } catch (e) {
      setResendMsg(e.response?.data?.detail || 'Failed to send')
    } finally {
      setResending(false)
    }
  }

  return (
    <div className="bg-indigo-50 border border-indigo-200 rounded-xl px-4 py-3 shrink-0 min-w-[200px]">
      <p className="text-xs font-semibold text-indigo-500 mb-1 uppercase tracking-wide">Parent invite code</p>
      <div className="flex items-center gap-2">
        <span className="text-xl font-bold font-mono text-indigo-700 tracking-widest">{student.student_code}</span>
        <button
          onClick={copy}
          className="text-xs text-indigo-500 hover:text-indigo-700 px-2 py-0.5 rounded border border-indigo-200 hover:border-indigo-400 transition-colors"
        >
          {copied ? '✓ Copied' : 'Copy'}
        </button>
      </div>
      {student.parent_email && !student.parent_linked && (
        <div className="mt-2">
          <p className="text-xs text-gray-500 truncate max-w-[180px]">{student.parent_email}</p>
          <button
            onClick={resend}
            disabled={resending}
            className="text-xs text-indigo-600 hover:underline disabled:opacity-50 mt-0.5"
          >
            {resending ? 'Sending…' : 'Resend email'}
          </button>
          {resendMsg && <p className="text-xs text-green-600 mt-0.5">{resendMsg}</p>}
        </div>
      )}
    </div>
  )
}

const STATUS_COLORS = {
  understood: 'text-green-600 bg-green-50',
  partial: 'text-amber-600 bg-amber-50',
  gap: 'text-red-600 bg-red-50',
}

export default function StudentDetail() {
  const { studentId } = useParams()
  const navigate = useNavigate()
  const [data, setData] = useState(null)
  const [reports, setReports] = useState([])
  const [teacherNotes, setTeacherNotes] = useState('')
  const [generatingReport, setGeneratingReport] = useState(false)
  const [selectedReport, setSelectedReport] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [detail, rpts] = await Promise.all([
        api.studentDetail(studentId),
        api.listReports(),
      ])
      setData(detail.data)
      const studentReports = rpts.data.filter((r) => r.student_id === studentId)
      setReports(studentReports)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [studentId])

  const handleGenerateReport = async () => {
    setGeneratingReport(true)
    try {
      await api.requestReport(studentId, teacherNotes)
      setTimeout(load, 3000)
    } finally {
      setGeneratingReport(false)
    }
  }

  const handleApprove = async (reportId) => {
    await api.approveReport(reportId, teacherNotes)
    load()
  }

  const handleViewReport = async (reportId) => {
    const res = await api.getReport(reportId)
    setSelectedReport(res.data)
  }

  if (loading) return <div className="p-8 text-gray-400 animate-pulse">Loading student data…</div>
  if (!data) return <div className="p-8 text-red-500">Student not found.</div>

  const { student, gap_profiles, early_warnings, interventions } = data

  return (
    <div className="flex h-[calc(100vh-52px)]">
      <div className="flex-1 overflow-auto p-6 max-w-5xl">
      <button onClick={() => navigate(-1)} className="text-indigo-600 text-sm hover:underline mb-4 flex items-center gap-1">
        ← Back
      </button>

      <div className="flex items-start justify-between mb-6 gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-800">{student.name}</h2>
          {student.parent_linked ? (
            <p className="text-green-600 text-sm mt-0.5 flex items-center gap-1">✓ Parent linked</p>
          ) : (
            <p className="text-amber-500 text-sm mt-0.5">Parent not yet registered</p>
          )}
        </div>

        {/* Invite code card */}
        <InviteCodeCard student={student} />

        {early_warnings.length > 0 && (
          <div className="bg-red-50 border border-red-200 rounded-lg px-4 py-2 text-sm text-red-700 shrink-0">
            Early warning: {early_warnings.join(', ')} (2+ weeks)
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Gap profile */}
        <div className="lg:col-span-2 space-y-4">
          <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5">
            <h3 className="font-semibold text-gray-800 mb-4">Gap Profile</h3>
            {Object.entries(gap_profiles).length === 0 ? (
              <p className="text-gray-400 text-sm">No assessments yet.</p>
            ) : (
              <div className="space-y-2">
                {Object.entries(gap_profiles).map(([conceptId, info]) => (
                  <div key={conceptId} className="flex items-center justify-between py-1.5 border-b border-gray-100 last:border-0">
                    <div>
                      <p className="text-sm font-medium text-gray-700">{info.display_name}</p>
                      {info.root_cause && (
                        <p className="text-xs text-gray-400">Root cause: {info.root_cause}</p>
                      )}
                      {info.error_type && (
                        <p className="text-xs text-gray-400">Error: {info.error_type?.replace(/_/g, ' ')}</p>
                      )}
                    </div>
                    <span className={`text-xs font-medium px-2.5 py-0.5 rounded-full ${STATUS_COLORS[info.status]}`}>
                      {info.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Interventions */}
          {interventions.length > 0 && (
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5">
              <h3 className="font-semibold text-gray-800 mb-4">Generated Exercises</h3>
              <div className="space-y-3">
                {interventions.map((iv) => (
                  <div key={iv.id} className="border border-gray-100 rounded-lg p-3">
                    <div className="flex items-center justify-between mb-2">
                      <span className={`text-xs px-2 py-0.5 rounded-full ${iv.status === 'completed' ? 'bg-green-100 text-green-700' : 'bg-amber-100 text-amber-700'}`}>
                        {iv.status}
                      </span>
                    </div>
                    {iv.generated_exercise && (
                      <div className="space-y-1">
                        {JSON.parse(iv.generated_exercise).map((q, i) => (
                          <p key={i} className="text-sm text-gray-700">
                            <span className="font-medium">{i + 1}. </span>{q.question}
                            <span className="text-gray-400 ml-2 text-xs">(Hint: {q.hint})</span>
                          </p>
                        ))}
                      </div>
                    )}
                    <textarea
                      defaultValue={iv.teacher_notes || ''}
                      placeholder="Add teacher notes…"
                      className="w-full mt-2 border border-gray-200 rounded-lg p-2 text-xs resize-none focus:outline-none focus:ring-1 focus:ring-indigo-400"
                      rows={2}
                      onBlur={async (e) => {
                        await api.updateIntervention(student.id, iv.id, { teacher_notes: e.target.value, status: 'assigned' })
                      }}
                    />
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Report panel */}
        <div className="space-y-4">
          <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5">
            <h3 className="font-semibold text-gray-800 mb-3">Weekly Report</h3>
            <textarea
              value={teacherNotes}
              onChange={(e) => setTeacherNotes(e.target.value)}
              placeholder="Add your observations (used in the report draft)…"
              rows={3}
              className="w-full border border-gray-300 rounded-lg p-3 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-indigo-400 mb-3"
            />
            <button
              onClick={handleGenerateReport}
              disabled={generatingReport}
              className="w-full bg-indigo-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors"
            >
              {generatingReport ? 'Generating…' : 'Generate draft report'}
            </button>
          </div>

          {reports.length > 0 && (
            <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-5">
              <h3 className="font-semibold text-gray-800 mb-3">Reports</h3>
              <div className="space-y-2">
                {reports.map((r) => (
                  <div key={r.id} className="flex items-center justify-between text-sm">
                    <button onClick={() => handleViewReport(r.id)} className="text-indigo-600 hover:underline">
                      {new Date(r.week_of).toLocaleDateString()}
                    </button>
                    <span className={`text-xs px-2 py-0.5 rounded-full ${
                      r.status === 'approved' ? 'bg-blue-100 text-blue-700' :
                      r.status === 'sent' ? 'bg-green-100 text-green-700' :
                      'bg-amber-100 text-amber-700'
                    }`}>{r.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {selectedReport && (
            <ReportView
              report={selectedReport}
              isTeacher
              onApprove={handleApprove}
            />
          )}
        </div>
      </div>
      </div>

      {/* Chat panel */}
      <aside className="w-72 border-l border-gray-200 h-full shrink-0">
        <ChatPanel
          placeholder={`Ask about ${student.name}…`}
        />
      </aside>
    </div>
  )
}
