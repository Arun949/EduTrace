/**
 * CF3 — Class gap heatmap.
 * Renders students × concepts, colored by gap status.
 */

import { useMemo } from 'react'

const STATUS_COLORS = {
  understood: 'bg-green-400',
  partial: 'bg-amber-400',
  gap: 'bg-red-400',
  unknown: 'bg-gray-200',
}

const STATUS_LABELS = {
  understood: 'Understood',
  partial: 'Partial',
  gap: 'Gap',
  unknown: 'Not assessed',
}

export default function Heatmap({ students, concepts, matrix, onStudentClick }) {
  // Only show concepts that have at least one assessment
  const activeConcepts = useMemo(() => {
    return concepts.filter((c) =>
      students.some((s) => matrix[s.id]?.[c.id])
    )
  }, [students, concepts, matrix])

  if (!students.length) {
    return <p className="text-gray-500 text-sm">No students in this class yet.</p>
  }

  return (
    <div className="overflow-auto">
      <div className="inline-block min-w-full">
        <table className="border-collapse text-xs">
          <thead>
            <tr>
              <th className="sticky left-0 bg-white z-10 px-3 py-2 text-left font-semibold text-gray-700 border-b border-r border-gray-200 min-w-[140px]">
                Student
              </th>
              {activeConcepts.map((c) => (
                <th
                  key={c.id}
                  className="px-2 py-1 text-gray-600 font-normal border-b border-gray-200 whitespace-nowrap"
                  title={c.display_name}
                >
                  <div className="transform -rotate-45 origin-bottom-left w-4 h-20 flex items-end">
                    <span className="truncate max-w-[80px] block">{c.display_name}</span>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {students.map((s) => (
              <tr key={s.id} className="hover:bg-indigo-50 cursor-pointer" onClick={() => onStudentClick?.(s)}>
                <td className="sticky left-0 bg-white z-10 px-3 py-2 font-medium text-gray-800 border-r border-b border-gray-100 whitespace-nowrap">
                  {s.name}
                </td>
                {activeConcepts.map((c) => {
                  const status = matrix[s.id]?.[c.id] || 'unknown'
                  return (
                    <td key={c.id} className="border-b border-gray-100 p-1">
                      <div
                        className={`w-5 h-5 rounded-sm mx-auto ${STATUS_COLORS[status]}`}
                        title={`${s.name} — ${c.display_name}: ${STATUS_LABELS[status]}`}
                      />
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Legend */}
      <div className="flex gap-4 mt-4 flex-wrap">
        {Object.entries(STATUS_LABELS).map(([status, label]) => (
          <div key={status} className="flex items-center gap-1.5 text-xs text-gray-600">
            <div className={`w-3 h-3 rounded-sm ${STATUS_COLORS[status]}`} />
            {label}
          </div>
        ))}
      </div>
    </div>
  )
}
