/**
 * CF3 — Teacher Dashboard.
 * Shows class selector, student heatmap, cluster view, assignments, and chat panel.
 */

import { useState, useEffect, useCallback } from 'react'
import { useNavigate } from 'react-router-dom'
import { api } from '../api/client'
import Heatmap from '../components/Heatmap'
import StudentCard from '../components/StudentCard'
import ChatPanel from '../components/ChatPanel'

const TABS = ['Heatmap', 'Students', 'Clusters', 'Assignments']

// ── empty question row ────────────────────────────────────────────────────────
const emptyQuestion = () => ({ question_text: '', correct_answer: '' })

export default function TeacherDashboard() {
  const navigate = useNavigate()
  const [classes, setClasses] = useState([])
  const [selectedClass, setSelectedClass] = useState(null)
  const [heatmapData, setHeatmapData] = useState(null)
  const [clusters, setClusters] = useState([])
  const [assignments, setAssignments] = useState([])
  const [tab, setTab] = useState('Heatmap')
  const [loading, setLoading] = useState(false)

  // ── Create class modal ──
  const [showCreateClass, setShowCreateClass] = useState(false)
  const [newClass, setNewClass] = useState({ name: '', subject: 'maths', students: [{ name: '', parent_email: '' }] })

  // ── Add student to existing class modal ──
  const [showAddStudent, setShowAddStudent] = useState(false)
  const [addStudentForm, setAddStudentForm] = useState({ name: '', parent_email: '' })
  const [addStudentResult, setAddStudentResult] = useState(null)

  // ── Create assignment modal ──
  const [showCreateAssignment, setShowCreateAssignment] = useState(false)
  const [assignmentForm, setAssignmentForm] = useState({ title: '', subject: 'maths', questions: [emptyQuestion()] })
  const [savingAssignment, setSavingAssignment] = useState(false)

  // ── PDF upload flow ──
  const [modalTab, setModalTab] = useState('pdf')         // 'pdf' | 'manual'
  const [pdfStep, setPdfStep] = useState('upload')        // 'upload' | 'review'
  const [pdfFile, setPdfFile] = useState(null)
  const [pdfParsing, setPdfParsing] = useState(false)
  const [pdfError, setPdfError] = useState('')
  const [pdfQuestions, setPdfQuestions] = useState([])    // [{question_text,concept_node_id,tagging_confidence,needs_review,correct_answer}]
  const [concepts, setConcepts] = useState({})            // {node_id: display_name}

  // ── Submit responses modal ──
  const [showSubmitResponses, setShowSubmitResponses] = useState(false)
  const [activeAssignment, setActiveAssignment] = useState(null)
  const [selectedStudent, setSelectedStudent] = useState('')
  const [responseInputs, setResponseInputs] = useState({}) // {question_id: response_text}
  const [submittingResponses, setSubmittingResponses] = useState(false)
  const [submitSuccess, setSubmitSuccess] = useState(false)

  useEffect(() => {
    api.listClasses().then((res) => {
      setClasses(res.data)
      if (res.data.length > 0) setSelectedClass(res.data[0])
    })
  }, [])

  const loadClassData = useCallback(async (cls) => {
    if (!cls) return
    setLoading(true)
    try {
      const [hm, cl, asgn] = await Promise.all([
        api.classHeatmap(cls.id),
        api.classClusters(cls.id),
        api.listAssignments(cls.id),
      ])
      setHeatmapData(hm.data)
      setClusters(cl.data)
      setAssignments(asgn.data)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadClassData(selectedClass) }, [selectedClass, loadClassData])

  // ── Create class ────────────────────────────────────────────────────────────
  const addClassStudent = () =>
    setNewClass((c) => ({ ...c, students: [...c.students, { name: '', parent_email: '' }] }))

  const removeClassStudent = (i) =>
    setNewClass((c) => ({ ...c, students: c.students.filter((_, idx) => idx !== i) }))

  const updateClassStudent = (i, field, value) =>
    setNewClass((c) => {
      const students = [...c.students]
      students[i] = { ...students[i], [field]: value }
      return { ...c, students }
    })

  const handleCreateClass = async (e) => {
    e.preventDefault()
    const validStudents = newClass.students.filter((s) => s.name.trim())
    await api.createClass({
      name: newClass.name,
      subject: newClass.subject,
      students: validStudents,
    })
    setShowCreateClass(false)
    const res = await api.listClasses()
    setClasses(res.data)
    setSelectedClass(res.data[res.data.length - 1])
    setNewClass({ name: '', subject: 'maths', students: [{ name: '', parent_email: '' }] })
  }

  // ── Add student to existing class ─────────────────────────────────────────
  const handleAddStudent = async (e) => {
    e.preventDefault()
    if (!selectedClass) return
    const res = await api.addStudent(selectedClass.id, addStudentForm)
    setAddStudentResult(res.data)
    await loadClassData(selectedClass)
    const cls = await api.listClasses()
    setClasses(cls.data)
    setSelectedClass(cls.data.find((c) => c.id === selectedClass.id) || selectedClass)
  }

  // ── Open assignment modal ───────────────────────────────────────────────────
  const openCreateAssignment = () => {
    setModalTab('pdf')
    setPdfStep('upload')
    setPdfFile(null)
    setPdfError('')
    setPdfQuestions([])
    setAssignmentForm({ title: '', subject: 'maths', questions: [emptyQuestion()] })
    if (Object.keys(concepts).length === 0) {
      api.getConcepts().then((res) => {
        const dict = {}
        res.data.forEach((c) => { dict[c.id] = c.display_name })
        setConcepts(dict)
      }).catch(() => {})
    }
    setShowCreateAssignment(true)
  }

  // ── PDF upload & parse ──────────────────────────────────────────────────────
  const handleParsePdf = async () => {
    if (!pdfFile || !assignmentForm.title.trim()) return
    setPdfParsing(true)
    setPdfError('')
    try {
      const res = await api.parsePdf(pdfFile)
      setPdfQuestions(res.data)
      setPdfStep('review')
    } catch (e) {
      setPdfError(e.response?.data?.detail || 'Failed to parse PDF. Please try again.')
    } finally {
      setPdfParsing(false)
    }
  }

  const updatePdfQuestion = (i, field, value) =>
    setPdfQuestions((qs) => qs.map((q, idx) => idx === i ? { ...q, [field]: value } : q))

  const removePdfQuestion = (i) =>
    setPdfQuestions((qs) => qs.filter((_, idx) => idx !== i))

  const handleCreateFromPdf = async (e) => {
    e.preventDefault()
    if (!selectedClass || pdfQuestions.length === 0) return
    setSavingAssignment(true)
    try {
      await api.createAssignment({
        class_id: selectedClass.id,
        title: assignmentForm.title,
        subject: assignmentForm.subject,
        questions: pdfQuestions.map((q) => ({
          question_text: q.question_text,
          correct_answer: q.correct_answer || '',
          concept_node_id: q.concept_node_id || undefined,
          tagging_confidence: q.tagging_confidence,
        })),
      })
      setShowCreateAssignment(false)
      await loadClassData(selectedClass)
      setTab('Assignments')
    } finally {
      setSavingAssignment(false)
    }
  }

  // ── Create assignment (manual) ──────────────────────────────────────────────
  const addQuestion = () =>
    setAssignmentForm((f) => ({ ...f, questions: [...f.questions, emptyQuestion()] }))

  const removeQuestion = (i) =>
    setAssignmentForm((f) => ({ ...f, questions: f.questions.filter((_, idx) => idx !== i) }))

  const updateQuestion = (i, field, value) =>
    setAssignmentForm((f) => {
      const qs = [...f.questions]
      qs[i] = { ...qs[i], [field]: value }
      return { ...f, questions: qs }
    })

  const handleCreateAssignment = async (e) => {
    e.preventDefault()
    if (!selectedClass) return
    setSavingAssignment(true)
    try {
      await api.createAssignment({
        class_id: selectedClass.id,
        title: assignmentForm.title,
        subject: assignmentForm.subject,
        questions: assignmentForm.questions.filter((q) => q.question_text.trim()),
      })
      setShowCreateAssignment(false)
      setAssignmentForm({ title: '', subject: 'maths', questions: [emptyQuestion()] })
      await loadClassData(selectedClass)
      setTab('Assignments')
    } finally {
      setSavingAssignment(false)
    }
  }

  // ── Submit student responses ────────────────────────────────────────────────
  const openSubmitResponses = async (assignment) => {
    setActiveAssignment(assignment)
    setSelectedStudent('')
    setResponseInputs({})
    setSubmitSuccess(false)

    // Fetch questions for this assignment so we can show them
    try {
      const res = await api.getReviewItems(assignment.id)
      // getReviewItems only returns needs_review items; fetch all via assignment detail
      // We'll load questions from the assignment directly using a light trick:
      // store the assignment with a questions array fetched from review endpoint fallback
      setActiveAssignment({ ...assignment, _questions: [] })
    } catch {}

    setShowSubmitResponses(true)
  }

  const handleSubmitResponses = async (e) => {
    e.preventDefault()
    if (!selectedStudent || !activeAssignment) return
    setSubmittingResponses(true)
    try {
      const responses = Object.entries(responseInputs)
        .filter(([, v]) => v.trim())
        .map(([question_id, response_text]) => ({ question_id, response_text }))
      await api.submitResponses(activeAssignment.id, { student_id: selectedStudent, responses })
      setSubmitSuccess(true)
      setTimeout(() => {
        setShowSubmitResponses(false)
        loadClassData(selectedClass)
      }, 1500)
    } finally {
      setSubmittingResponses(false)
    }
  }

  const gapSummaryForStudent = (studentId) => heatmapData?.matrix?.[studentId] || {}

  return (
    <div className="flex h-[calc(100vh-52px)]">
      {/* Sidebar */}
      <aside className="w-56 bg-white border-r border-gray-200 p-4 flex flex-col gap-2 overflow-y-auto">
        <div className="flex items-center justify-between mb-2">
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Classes</p>
          <button onClick={() => setShowCreateClass(true)} className="text-indigo-600 text-xs hover:underline">+ New</button>
        </div>
        {classes.map((c) => (
          <button
            key={c.id}
            onClick={() => setSelectedClass(c)}
            className={`text-left px-3 py-2 rounded-lg text-sm transition-colors ${
              selectedClass?.id === c.id ? 'bg-indigo-600 text-white' : 'hover:bg-gray-100 text-gray-700'
            }`}
          >
            <p className="font-medium">{c.name}</p>
            <p className={`text-xs ${selectedClass?.id === c.id ? 'text-indigo-200' : 'text-gray-400'}`}>{c.student_count} students</p>
          </button>
        ))}
        {classes.length === 0 && <p className="text-gray-400 text-xs">No classes yet</p>}
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-auto p-6">
        {!selectedClass ? (
          <div className="text-center mt-24 text-gray-400">
            <p className="text-lg font-medium">Create a class to get started</p>
            <button
              onClick={() => setShowCreateClass(true)}
              className="mt-4 bg-indigo-600 text-white px-6 py-2.5 rounded-lg hover:bg-indigo-700 transition-colors"
            >
              Create class
            </button>
          </div>
        ) : (
          <>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-xl font-bold text-gray-800">{selectedClass.name}</h2>
              <div className="flex items-center gap-3">
                <span className="text-sm text-gray-500">{selectedClass.subject}</span>
                <button
                  onClick={() => { setAddStudentForm({ name: '', parent_email: '' }); setAddStudentResult(null); setShowAddStudent(true) }}
                  className="border border-indigo-300 text-indigo-600 px-4 py-1.5 rounded-lg text-sm font-medium hover:bg-indigo-50 transition-colors"
                >
                  + Add student
                </button>
                <button
                  onClick={openCreateAssignment}
                  className="bg-indigo-600 text-white px-4 py-1.5 rounded-lg text-sm font-medium hover:bg-indigo-700 transition-colors"
                >
                  + Upload coursework
                </button>
              </div>
            </div>

            {/* Tabs */}
            <div className="flex gap-1 mb-6 bg-gray-100 rounded-lg p-1 w-fit">
              {TABS.map((t) => (
                <button
                  key={t}
                  onClick={() => setTab(t)}
                  className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
                    tab === t ? 'bg-white shadow-sm text-indigo-700' : 'text-gray-600 hover:text-gray-800'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            {loading ? (
              <div className="text-gray-400 text-sm animate-pulse">Loading data…</div>
            ) : (
              <>
                {tab === 'Heatmap' && heatmapData && (
                  <Heatmap
                    students={heatmapData.students}
                    concepts={heatmapData.concepts}
                    matrix={heatmapData.matrix}
                    onStudentClick={(s) => navigate(`/students/${s.id}`)}
                  />
                )}

                {tab === 'Students' && heatmapData && (
                  <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
                    {heatmapData.students.map((s) => (
                      <StudentCard
                        key={s.id}
                        student={s}
                        gapSummary={gapSummaryForStudent(s.id)}
                        onClick={() => navigate(`/students/${s.id}`)}
                      />
                    ))}
                  </div>
                )}

                {tab === 'Clusters' && (
                  <ClusterTab
                    clusters={clusters}
                    classId={selectedClass?.id}
                    onNavigate={(id) => navigate(`/students/${id}`)}
                  />
                )}

                {tab === 'Assignments' && (
                  <div className="space-y-3">
                    <div className="flex items-center justify-between">
                      <p className="text-sm text-gray-500">{assignments.length} assignment{assignments.length !== 1 ? 's' : ''}</p>
                      <button
                        onClick={openCreateAssignment}
                        className="text-indigo-600 text-sm hover:underline"
                      >
                        + New assignment
                      </button>
                    </div>
                    {assignments.length === 0 && (
                      <div className="text-center py-16 text-gray-400">
                        <p className="text-4xl mb-3">📋</p>
                        <p className="font-medium">No assignments yet</p>
                        <p className="text-sm mt-1">Click "+ Upload coursework" to add your first assignment</p>
                      </div>
                    )}
                    {assignments.map((a) => (
                      <div key={a.id} className="bg-white rounded-xl border border-gray-200 p-4 flex items-center justify-between">
                        <div>
                          <p className="font-medium text-gray-800">{a.title}</p>
                          <p className="text-gray-400 text-xs mt-0.5">{a.subject} · {new Date(a.created_at).toLocaleDateString()}</p>
                        </div>
                        <button
                          onClick={() => openSubmitResponses(a)}
                          className="text-sm bg-indigo-50 text-indigo-700 hover:bg-indigo-100 px-3 py-1.5 rounded-lg font-medium transition-colors"
                        >
                          Submit responses
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </>
            )}
          </>
        )}
      </main>

      {/* Chat panel */}
      <aside className="w-72 border-l border-gray-200 h-full">
        <ChatPanel classId={selectedClass?.id} placeholder="Ask about your class or a student…" />
      </aside>

      {/* ── Create class modal ─────────────────────────────────────────────── */}
      {showCreateClass && (
        <Modal onClose={() => setShowCreateClass(false)} title="New class" wide>
          <form onSubmit={handleCreateClass} className="space-y-4">
            <div className="flex gap-3">
              <input
                value={newClass.name}
                onChange={(e) => setNewClass({ ...newClass, name: e.target.value })}
                placeholder="Class name (e.g. Year 5 Maths)"
                required
                className={`${inputCls} flex-1`}
              />
              <select
                value={newClass.subject}
                onChange={(e) => setNewClass({ ...newClass, subject: e.target.value })}
                className={`${inputCls} w-32`}
              >
                <option value="maths">Maths</option>
                <option value="literacy">Literacy</option>
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between mb-2">
                <p className="text-xs font-semibold text-gray-500">Students</p>
                <p className="text-xs text-gray-400">Parent email optional — sends invite automatically</p>
              </div>
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {newClass.students.map((s, i) => (
                  <div key={i} className="flex gap-2 items-center">
                    <input
                      value={s.name}
                      onChange={(e) => updateClassStudent(i, 'name', e.target.value)}
                      placeholder={`Student ${i + 1} name`}
                      required
                      className={`${inputCls} flex-1`}
                    />
                    <input
                      value={s.parent_email}
                      onChange={(e) => updateClassStudent(i, 'parent_email', e.target.value)}
                      placeholder="Parent email (optional)"
                      type="email"
                      className={`${inputCls} flex-1`}
                    />
                    {newClass.students.length > 1 && (
                      <button type="button" onClick={() => removeClassStudent(i)} className="text-gray-300 hover:text-red-400 text-xl leading-none shrink-0">×</button>
                    )}
                  </div>
                ))}
              </div>
              <button type="button" onClick={addClassStudent} className="text-sm text-indigo-600 hover:underline mt-2">
                + Add another student
              </button>
            </div>

            <ModalButtons onCancel={() => setShowCreateClass(false)} label="Create class" />
          </form>
        </Modal>
      )}

      {/* ── Add student to class modal ──────────────────────────────────────── */}
      {showAddStudent && (
        <Modal onClose={() => { setShowAddStudent(false); setAddStudentResult(null) }} title={`Add student to ${selectedClass?.name}`}>
          {addStudentResult ? (
            <div className="space-y-4">
              <div className="bg-green-50 border border-green-200 rounded-xl p-4 text-center">
                <p className="text-green-700 font-semibold text-lg">{addStudentResult.name} added</p>
                <p className="text-gray-500 text-sm mt-1">Share this invite code with their parent:</p>
                <p className="text-3xl font-bold font-mono text-indigo-700 mt-2 tracking-widest">{addStudentResult.student_code}</p>
                {addStudentResult.invite_sent && (
                  <p className="text-green-600 text-sm mt-2">✓ Invite email sent to {addStudentResult.parent_email}</p>
                )}
                {!addStudentResult.invite_sent && addStudentResult.parent_email && (
                  <p className="text-amber-600 text-sm mt-2">Email not sent — SMTP not configured. Share code manually.</p>
                )}
              </div>
              <button
                onClick={() => { setShowAddStudent(false); setAddStudentResult(null) }}
                className="w-full bg-indigo-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-indigo-700"
              >
                Done
              </button>
            </div>
          ) : (
            <form onSubmit={handleAddStudent} className="space-y-3">
              <input
                value={addStudentForm.name}
                onChange={(e) => setAddStudentForm({ ...addStudentForm, name: e.target.value })}
                placeholder="Student name"
                required
                className={inputCls}
              />
              <input
                value={addStudentForm.parent_email}
                onChange={(e) => setAddStudentForm({ ...addStudentForm, parent_email: e.target.value })}
                placeholder="Parent email (optional — sends invite automatically)"
                type="email"
                className={inputCls}
              />
              <ModalButtons onCancel={() => setShowAddStudent(false)} label="Add & send invite" />
            </form>
          )}
        </Modal>
      )}

      {/* ── Create assignment modal ────────────────────────────────────────── */}
      {showCreateAssignment && (
        <Modal onClose={() => setShowCreateAssignment(false)} title="Upload coursework" wide>
          {/* Tab switcher */}
          <div className="flex gap-1 mb-5 bg-gray-100 rounded-lg p-1 w-fit">
            {[['pdf', 'Upload PDF'], ['manual', 'Type manually']].map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => { setModalTab(key); if (key === 'pdf') setPdfStep('upload') }}
                className={`px-4 py-1.5 rounded-md text-sm font-medium transition-colors ${
                  modalTab === key ? 'bg-white shadow-sm text-indigo-700' : 'text-gray-600 hover:text-gray-800'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Title + subject (shared) */}
          <div className="flex gap-3 mb-4">
            <input
              value={assignmentForm.title}
              onChange={(e) => setAssignmentForm({ ...assignmentForm, title: e.target.value })}
              placeholder="Assignment title (e.g. Year 8 Fractions Test)"
              required
              className={`${inputCls} flex-1`}
            />
            <select
              value={assignmentForm.subject}
              onChange={(e) => setAssignmentForm({ ...assignmentForm, subject: e.target.value })}
              className={`${inputCls} w-32`}
            >
              <option value="maths">Maths</option>
              <option value="literacy">Literacy</option>
            </select>
          </div>

          {/* ── PDF mode ── */}
          {modalTab === 'pdf' && pdfStep === 'upload' && (
            <div className="space-y-4">
              <label className="flex flex-col items-center justify-center border-2 border-dashed border-gray-300 rounded-xl p-8 cursor-pointer hover:border-indigo-400 hover:bg-indigo-50 transition-colors">
                <span className="text-3xl mb-2">📄</span>
                <span className="text-sm font-medium text-gray-700">
                  {pdfFile ? pdfFile.name : 'Click to select PDF'}
                </span>
                <span className="text-xs text-gray-400 mt-1">Typed PDF only — handwritten scans not yet supported</span>
                <input
                  type="file"
                  accept=".pdf"
                  className="hidden"
                  onChange={(e) => { setPdfFile(e.target.files[0]); setPdfError('') }}
                />
              </label>
              {pdfError && <p className="text-red-500 text-sm">{pdfError}</p>}
              <p className="text-xs text-gray-400">
                The AI will extract each question, then automatically tag it to a maths concept.
                You'll review and correct the tags before the assignment goes live.
              </p>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={handleParsePdf}
                  disabled={!pdfFile || !assignmentForm.title.trim() || pdfParsing}
                  className="flex-1 bg-indigo-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
                >
                  {pdfParsing ? 'Extracting questions…' : 'Extract & tag questions →'}
                </button>
                <button
                  type="button"
                  onClick={() => setShowCreateAssignment(false)}
                  className="flex-1 border border-gray-300 rounded-lg py-2 text-sm text-gray-600 hover:bg-gray-50"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}

          {/* ── PDF review step ── */}
          {modalTab === 'pdf' && pdfStep === 'review' && (
            <form onSubmit={handleCreateFromPdf} className="space-y-4">
              <div className="flex items-center justify-between">
                <p className="text-sm font-semibold text-gray-700">
                  {pdfQuestions.length} question{pdfQuestions.length !== 1 ? 's' : ''} extracted
                  <span className="ml-2 text-xs font-normal text-gray-400">— review tags, add answers, then create</span>
                </p>
                <button
                  type="button"
                  onClick={() => { setPdfStep('upload'); setPdfQuestions([]) }}
                  className="text-xs text-indigo-600 hover:underline"
                >
                  ← Re-upload
                </button>
              </div>

              <div className="space-y-3 max-h-96 overflow-y-auto pr-1">
                {pdfQuestions.map((q, i) => (
                  <div
                    key={i}
                    className={`rounded-lg border p-3 space-y-2 ${
                      q.needs_review ? 'border-amber-300 bg-amber-50' : 'border-gray-200 bg-gray-50'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <span className="text-xs font-semibold text-gray-500 shrink-0">Q{i + 1}</span>
                        {q.needs_review && (
                          <span className="text-xs bg-amber-200 text-amber-800 px-1.5 py-0.5 rounded-full shrink-0">
                            Review tag
                          </span>
                        )}
                        {!q.needs_review && q.tagging_confidence >= 0.7 && (
                          <span className="text-xs bg-green-100 text-green-700 px-1.5 py-0.5 rounded-full shrink-0">
                            {Math.round(q.tagging_confidence * 100)}% confident
                          </span>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => removePdfQuestion(i)}
                        className="text-gray-300 hover:text-red-400 text-lg leading-none shrink-0"
                      >
                        ×
                      </button>
                    </div>

                    <textarea
                      value={q.question_text}
                      onChange={(e) => updatePdfQuestion(i, 'question_text', e.target.value)}
                      rows={2}
                      className={inputCls}
                    />

                    <div className="flex gap-2">
                      <div className="flex-1">
                        <label className="block text-xs text-gray-500 mb-1">Concept tag</label>
                        <select
                          value={q.concept_node_id || ''}
                          onChange={(e) => updatePdfQuestion(i, 'concept_node_id', e.target.value)}
                          className={inputCls}
                        >
                          <option value="">— select concept —</option>
                          {Object.entries(concepts).map(([id, name]) => (
                            <option key={id} value={id}>{name}</option>
                          ))}
                        </select>
                      </div>
                      <div className="flex-1">
                        <label className="block text-xs text-gray-500 mb-1">Correct answer</label>
                        <input
                          value={q.correct_answer}
                          onChange={(e) => updatePdfQuestion(i, 'correct_answer', e.target.value)}
                          placeholder="e.g. 1"
                          className={inputCls}
                        />
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              <ModalButtons
                onCancel={() => setShowCreateAssignment(false)}
                label={savingAssignment ? 'Creating…' : `Create assignment (${pdfQuestions.length} questions)`}
                disabled={savingAssignment || pdfQuestions.length === 0}
              />
            </form>
          )}

          {/* ── Manual mode ── */}
          {modalTab === 'manual' && (
            <form onSubmit={handleCreateAssignment} className="space-y-4">
              <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
                {assignmentForm.questions.map((q, i) => (
                  <div key={i} className="bg-gray-50 rounded-lg p-3 space-y-2">
                    <div className="flex items-center justify-between">
                      <p className="text-xs font-semibold text-gray-500">Question {i + 1}</p>
                      {assignmentForm.questions.length > 1 && (
                        <button type="button" onClick={() => removeQuestion(i)} className="text-red-400 text-xs hover:text-red-600">
                          Remove
                        </button>
                      )}
                    </div>
                    <textarea
                      value={q.question_text}
                      onChange={(e) => updateQuestion(i, 'question_text', e.target.value)}
                      placeholder="Question text (e.g. What is 3/4 + 1/4?)"
                      rows={2}
                      required
                      className={inputCls}
                    />
                    <input
                      value={q.correct_answer}
                      onChange={(e) => updateQuestion(i, 'correct_answer', e.target.value)}
                      placeholder="Correct answer (optional but improves AI tagging)"
                      className={inputCls}
                    />
                  </div>
                ))}
              </div>
              <button type="button" onClick={addQuestion} className="text-sm text-indigo-600 hover:underline">
                + Add another question
              </button>
              <p className="text-xs text-gray-400">
                AI will tag each question to a curriculum concept in the background. Low-confidence tags will be flagged for review.
              </p>
              <ModalButtons
                onCancel={() => setShowCreateAssignment(false)}
                label={savingAssignment ? 'Saving…' : 'Save assignment'}
                disabled={savingAssignment}
              />
            </form>
          )}
        </Modal>
      )}

      {/* ── Submit student responses modal ─────────────────────────────────── */}
      {showSubmitResponses && activeAssignment && heatmapData && (
        <Modal onClose={() => setShowSubmitResponses(false)} title={`Submit responses — ${activeAssignment.title}`} wide>
          {submitSuccess ? (
            <div className="text-center py-8">
              <p className="text-4xl mb-3">✅</p>
              <p className="font-medium text-green-700">Responses submitted!</p>
              <p className="text-sm text-gray-500 mt-1">AI diagnosis is running in the background. Check the heatmap in a moment.</p>
            </div>
          ) : (
            <form onSubmit={handleSubmitResponses} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-500 mb-1">Select student</label>
                <select
                  value={selectedStudent}
                  onChange={(e) => setSelectedStudent(e.target.value)}
                  required
                  className={inputCls}
                >
                  <option value="">— choose student —</option>
                  {heatmapData.students.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-500 mb-2">Type student responses</label>
                <ResponseInputSection
                  assignmentId={activeAssignment.id}
                  responseInputs={responseInputs}
                  setResponseInputs={setResponseInputs}
                />
              </div>

              <ModalButtons
                onCancel={() => setShowSubmitResponses(false)}
                label={submittingResponses ? 'Submitting…' : 'Submit & run AI diagnosis'}
                disabled={submittingResponses || !selectedStudent}
              />
            </form>
          )}
        </Modal>
      )}
    </div>
  )
}

// ── Shared sub-components ─────────────────────────────────────────────────────

function ClusterTab({ clusters, classId, onNavigate }) {
  const [assigningId, setAssigningId] = useState(null)
  const [assignedMsg, setAssignedMsg] = useState({})

  const handleAssign = async (clusterId) => {
    setAssigningId(clusterId)
    try {
      const res = await api.assignGroupExercises(classId, clusterId)
      setAssignedMsg((m) => ({ ...m, [clusterId]: `${res.data.queued} exercise set${res.data.queued !== 1 ? 's' : ''} queued` }))
    } catch {
      setAssignedMsg((m) => ({ ...m, [clusterId]: 'Failed — try again' }))
    } finally {
      setAssigningId(null)
    }
  }

  if (clusters.length === 0) {
    return <p className="text-gray-400 text-sm">No cluster data yet — submit some student responses first.</p>
  }

  return (
    <div className="space-y-4">
      {clusters.map((cluster) => (
        <div key={cluster.cluster_id} className="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
          <div className="flex items-start justify-between gap-3 mb-2">
            <div>
              <p className="font-semibold text-gray-800">
                Group {cluster.cluster_id + 1} — {cluster.student_count} student{cluster.student_count !== 1 ? 's' : ''}
              </p>
              {cluster.shared_root_causes.length > 0 && (
                <p className="text-sm text-red-600 mt-0.5">
                  Shared root cause: {cluster.shared_root_causes.join(', ')}
                </p>
              )}
            </div>
            <div className="text-right shrink-0">
              <button
                onClick={() => handleAssign(cluster.cluster_id)}
                disabled={assigningId === cluster.cluster_id}
                className="text-sm bg-indigo-600 text-white px-3 py-1.5 rounded-lg hover:bg-indigo-700 disabled:opacity-50 transition-colors"
              >
                {assigningId === cluster.cluster_id ? 'Assigning…' : 'Assign exercises to group'}
              </button>
              {assignedMsg[cluster.cluster_id] && (
                <p className="text-xs text-green-600 mt-1">{assignedMsg[cluster.cluster_id]}</p>
              )}
            </div>
          </div>
          <div className="flex flex-wrap gap-2 mt-3">
            {cluster.students.map((s) => (
              <button
                key={s.id}
                onClick={() => onNavigate(s.id)}
                className="bg-indigo-50 text-indigo-700 text-xs px-2.5 py-1 rounded-full hover:bg-indigo-100 transition-colors"
              >
                {s.name}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

const inputCls = 'w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400'

function Modal({ children, onClose, title, wide = false }) {
  return (
    <div className="fixed inset-0 bg-black/40 flex items-center justify-center z-50 p-4">
      <div className={`bg-white rounded-2xl shadow-xl p-6 w-full ${wide ? 'max-w-2xl' : 'max-w-sm'}`}>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-lg font-bold text-gray-800">{title}</h3>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-xl leading-none">&times;</button>
        </div>
        {children}
      </div>
    </div>
  )
}

function ModalButtons({ onCancel, label, disabled = false }) {
  return (
    <div className="flex gap-2 pt-1">
      <button
        type="submit"
        disabled={disabled}
        className="flex-1 bg-indigo-600 text-white rounded-lg py-2 text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
      >
        {label}
      </button>
      <button
        type="button"
        onClick={onCancel}
        className="flex-1 border border-gray-300 rounded-lg py-2 text-sm text-gray-600 hover:bg-gray-50"
      >
        Cancel
      </button>
    </div>
  )
}

// Fetches questions for an assignment and renders response inputs
function ResponseInputSection({ assignmentId, responseInputs, setResponseInputs }) {
  const [questions, setQuestions] = useState([])
  const [loadingQ, setLoadingQ] = useState(true)

  useEffect(() => {
    api.getAssignmentQuestions(assignmentId)
      .then((res) => setQuestions(res.data))
      .catch(() => setQuestions([]))
      .finally(() => setLoadingQ(false))
  }, [assignmentId])

  if (loadingQ) return <p className="text-gray-400 text-sm animate-pulse">Loading questions…</p>

  if (questions.length === 0) {
    return (
      <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-700">
        Questions are still being tagged by the AI. Please wait a moment and try again.
        <br />
        <span className="text-xs text-amber-600 mt-1 block">
          (The AI concept tagging runs in the background after you create an assignment.)
        </span>
      </div>
    )
  }

  return (
    <div className="space-y-3 max-h-64 overflow-y-auto pr-1">
      {questions.map((q, i) => (
        <div key={q.id} className="bg-gray-50 rounded-lg p-3">
          <p className="text-sm font-medium text-gray-700 mb-1">
            Q{i + 1}: {q.question_text}
          </p>
          {q.concept_node_id && (
            <p className="text-xs text-indigo-500 mb-1.5">Concept: {q.concept_node_id.replace(/_/g, ' ')}</p>
          )}
          <input
            value={responseInputs[q.id] || ''}
            onChange={(e) => setResponseInputs((prev) => ({ ...prev, [q.id]: e.target.value }))}
            placeholder="Student's answer…"
            className="w-full border border-gray-300 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-400"
          />
        </div>
      ))}
    </div>
  )
}
