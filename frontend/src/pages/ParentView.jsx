/**
 * Parent view — weekly reports + chat assistant.
 * Parents see only their linked child's approved/sent reports.
 */

import { useState, useEffect } from 'react'
import { api } from '../api/client'
import ReportView from '../components/ReportView'
import ChatPanel from '../components/ChatPanel'

export default function ParentView() {
  const [reports, setReports] = useState([])
  const [selectedReport, setSelectedReport] = useState(null)
  const [linked, setLinked] = useState(true)
  const [studentCode, setStudentCode] = useState('')
  const [linkError, setLinkError] = useState('')
  const [loading, setLoading] = useState(true)

  const loadReports = async () => {
    setLoading(true)
    try {
      const res = await api.parentReports()
      setReports(res.data)
      if (res.data.length > 0) setSelectedReport(res.data[0])
      setLinked(true)
    } catch (err) {
      if (err.response?.status === 404) setLinked(false)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadReports() }, [])

  const handleLink = async (e) => {
    e.preventDefault()
    setLinkError('')
    try {
      await api.linkStudent(studentCode)
      loadReports()
    } catch (err) {
      setLinkError(err.response?.data?.detail || 'Invalid code')
    }
  }

  if (loading) return <div className="p-8 text-gray-400 animate-pulse">Loading…</div>

  if (!linked) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="bg-white rounded-2xl shadow-lg p-8 w-full max-w-sm">
          <h2 className="text-xl font-bold text-gray-800 mb-2">Link your child's account</h2>
          <p className="text-gray-500 text-sm mb-6">Enter the student code provided by your child's teacher.</p>
          <form onSubmit={handleLink} className="space-y-3">
            <input
              value={studentCode}
              onChange={(e) => setStudentCode(e.target.value.toUpperCase())}
              placeholder="e.g. A1B2C3D4"
              required
              className="w-full border border-gray-300 rounded-lg px-4 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-indigo-400"
            />
            {linkError && <p className="text-red-500 text-sm">{linkError}</p>}
            <button type="submit" className="w-full bg-indigo-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-indigo-700">
              Link account
            </button>
          </form>
        </div>
      </div>
    )
  }

  return (
    <div className="flex h-[calc(100vh-52px)]">
      {/* Report list */}
      <aside className="w-56 bg-white border-r border-gray-200 p-4 overflow-y-auto">
        <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Weekly Reports</p>
        {reports.length === 0 && <p className="text-gray-400 text-xs">No reports yet.</p>}
        {reports.map((r) => (
          <button
            key={r.id}
            onClick={() => setSelectedReport(r)}
            className={`w-full text-left px-3 py-2 rounded-lg text-sm mb-1 transition-colors ${
              selectedReport?.id === r.id ? 'bg-indigo-600 text-white' : 'hover:bg-gray-100 text-gray-700'
            }`}
          >
            Week of {new Date(r.week_of).toLocaleDateString()}
          </button>
        ))}
      </aside>

      {/* Report view */}
      <main className="flex-1 overflow-auto p-6">
        {selectedReport ? (
          <ReportView report={selectedReport} isTeacher={false} />
        ) : (
          <div className="text-center mt-24 text-gray-400">
            <p>No reports available yet. Check back after your child's teacher has approved a weekly report.</p>
          </div>
        )}
      </main>

      {/* Chat panel */}
      <aside className="w-72 border-l border-gray-200 h-full">
        <ChatPanel placeholder="Ask about your child's progress…" />
      </aside>
    </div>
  )
}
