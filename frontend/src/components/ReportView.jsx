/**
 * CF4 — Parent report viewer.
 */

import { useState } from 'react'
import { api } from '../api/client'

export default function ReportView({ report, onApprove, isTeacher = false }) {
  const [downloading, setDownloading] = useState(false)

  if (!report) return null
  const { content, status, week_of } = report

  const statusBadge = {
    draft: 'bg-amber-100 text-amber-700',
    approved: 'bg-blue-100 text-blue-700',
    sent: 'bg-green-100 text-green-700',
  }

  const handleDownloadPdf = async () => {
    setDownloading(true)
    try {
      const res = await api.downloadReportPdf(report.id)
      const url = URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }))
      const a = document.createElement('a')
      a.href = url
      a.download = `EduTrace_Report_${week_of}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch (e) {
      alert('Could not download PDF. Make sure the report is approved.')
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm p-6 space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold text-gray-800">Week of {week_of}</h3>
        <div className="flex items-center gap-2">
          {status !== 'draft' && (
            <button
              onClick={handleDownloadPdf}
              disabled={downloading}
              className="text-xs text-indigo-600 hover:text-indigo-800 border border-indigo-200 hover:border-indigo-400 px-2.5 py-1 rounded-full transition-colors disabled:opacity-50"
            >
              {downloading ? 'Generating…' : '↓ Download PDF'}
            </button>
          )}
          <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${statusBadge[status] || ''}`}>
            {status}
          </span>
        </div>
      </div>

      {content ? (
        <div className="space-y-4 text-sm text-gray-700">
          <div>
            <p className="font-medium text-gray-900 mb-1">Summary</p>
            <p>{content.summary}</p>
          </div>
          <div>
            <p className="font-medium text-gray-900 mb-1">What went well</p>
            <p>{content.what_understood}</p>
          </div>
          <div>
            <p className="font-medium text-gray-900 mb-1">What to work on</p>
            <p>{content.what_struggled}</p>
          </div>
          {content.parent_actions?.length > 0 && (
            <div>
              <p className="font-medium text-gray-900 mb-1">What you can do at home</p>
              <ol className="list-decimal list-inside space-y-1">
                {content.parent_actions.map((action, i) => (
                  <li key={i}>{action}</li>
                ))}
              </ol>
            </div>
          )}
          {content.teacher_notes && (
            <div className="bg-indigo-50 rounded-lg p-3">
              <p className="font-medium text-indigo-800 mb-1">Teacher's note</p>
              <p className="text-indigo-700">{content.teacher_notes}</p>
            </div>
          )}
        </div>
      ) : (
        <p className="text-gray-400 text-sm">Report is being generated…</p>
      )}

      {isTeacher && status === 'draft' && onApprove && (
        <button
          onClick={() => onApprove(report.id)}
          className="mt-2 w-full bg-green-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-green-700 transition-colors"
        >
          Approve & send to parent
        </button>
      )}
    </div>
  )
}
