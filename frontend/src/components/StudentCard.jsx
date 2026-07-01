/**
 * CF3 — Student summary card for the dashboard list view.
 */

const STATUS_DOT = {
  gap: 'bg-red-500',
  partial: 'bg-amber-400',
  understood: 'bg-green-500',
}

export default function StudentCard({ student, gapSummary, onClick }) {
  const gapCount = Object.values(gapSummary || {}).filter((s) => s === 'gap').length
  const partialCount = Object.values(gapSummary || {}).filter((s) => s === 'partial').length

  return (
    <div
      onClick={onClick}
      className="bg-white rounded-xl border border-gray-200 shadow-sm p-4 cursor-pointer hover:shadow-md hover:border-indigo-300 transition-all"
    >
      <div className="flex items-center justify-between mb-3">
        <p className="font-semibold text-gray-800">{student.name}</p>
        <span className="text-xs text-gray-400 font-mono">{student.student_code}</span>
      </div>
      <div className="flex gap-3 text-xs">
        {gapCount > 0 && (
          <div className="flex items-center gap-1 text-red-600">
            <span className={`w-2 h-2 rounded-full ${STATUS_DOT.gap}`} />
            {gapCount} gap{gapCount > 1 ? 's' : ''}
          </div>
        )}
        {partialCount > 0 && (
          <div className="flex items-center gap-1 text-amber-600">
            <span className={`w-2 h-2 rounded-full ${STATUS_DOT.partial}`} />
            {partialCount} partial
          </div>
        )}
        {gapCount === 0 && partialCount === 0 && (
          <div className="flex items-center gap-1 text-green-600">
            <span className={`w-2 h-2 rounded-full ${STATUS_DOT.understood}`} />
            On track
          </div>
        )}
      </div>
    </div>
  )
}
