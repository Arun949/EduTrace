# EduTrace — AI-Powered Learning Diagnostics

EduTrace is a full-stack web application that helps teachers identify learning gaps, cluster students by shared root causes, generate targeted exercises, and send AI-written progress reports to parents — all driven by a knowledge-graph-backed diagnostic pipeline.

---

## Screenshots

### Login
![Login page](docs/screenshots/01_login.png)

### Teacher Dashboard — Gap Heatmap
Real-time colour-coded heatmap showing each student's mastery status per concept (green = understood, amber = partial, red = gap).

![Teacher heatmap](docs/screenshots/02_teacher_heatmap.png)

### Students Tab
Card view of all students in the class with gap summaries at a glance.

![Students tab](docs/screenshots/03_students_tab.png)

### Clusters Tab — AI Grouping + One-Click Exercise Assignment
Students are automatically clustered by shared root-cause gaps. One click triggers personalised exercise generation for every student in the group.

![Clusters tab](docs/screenshots/04_clusters_tab.png)

### Assignments Tab
List of all uploaded assignments with a "Submit responses" action per assignment.

![Assignments tab](docs/screenshots/05_assignments_tab.png)

### Student Detail — Gap Profile, Exercises & Parent Invite
Full diagnostic breakdown per student: gap profile with root causes, AI-generated exercises, early-warning flags, weekly report generation, and a parent invite code.

![Student detail](docs/screenshots/06_student_detail.png)

### EduTrace Assistant (AI Chat)
Context-aware chat panel available on every screen. Teachers can ask questions about their class and get AI-powered answers.

![Chat panel](docs/screenshots/07_dashboard_with_chat.png)

### Upload Coursework Modal (PDF → AI Extract → Tag)
Upload a PDF exam paper. Gemini extracts each question, auto-tags it to a maths/literacy concept with a confidence score, then opens a review UI before the assignment goes live.

![Upload modal](docs/screenshots/08_upload_modal.png)

### Create Class
Create a class with student names and optional parent emails. Invite codes are generated automatically and sent via email.

![Create class modal](docs/screenshots/09_create_class_modal.png)

### Add Student + Parent Invite
Add students to an existing class. The system generates an 8-character invite code and emails it to the parent automatically.

![Add student modal](docs/screenshots/10_add_student_modal.png)

---

## Features

| Feature | Description |
|---|---|
| **PDF Upload Pipeline** | Upload an exam PDF → Gemini extracts questions → auto-tags each to a curriculum concept → teacher reviews |
| **AI Diagnosis** | Every student response is diagnosed via Gemini: correct / partial / gap + error type |
| **Knowledge Graph** | 33-node maths graph + 20-node literacy graph with prerequisite edges for root-cause tracing |
| **Gap Heatmap** | Class-wide colour-coded matrix of student mastery per concept |
| **AI Clustering** | Students grouped by shared root-cause gaps using KMeans |
| **Exercise Generation** | Gemini generates 3 targeted exercises per gap with hints |
| **Parent Reports** | AI-drafted weekly progress reports with parent-friendly language, teacher approval, PDF download |
| **Parent Invite Flow** | 8-char invite code per student, auto-email via Gmail SMTP, parent self-registers and auto-links |
| **EduTrace Assistant** | RAG-based chat panel: ask about your class, any student, or curriculum topics |
| **Early Warnings** | Flags concepts where a student has been in "gap" for 2+ consecutive weeks |
| **Group Exercise Assignment** | One click assigns exercises to all students in a cluster simultaneously |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18, Vite, Tailwind CSS |
| **Backend** | FastAPI, SQLAlchemy, Alembic |
| **AI / ML** | Google Gemini 2.5 Flash (via `google-generativeai`), NetworkX (knowledge graphs), scikit-learn (KMeans clustering) |
| **Task Queue** | Celery + Redis |
| **Database** | PostgreSQL |
| **PDF Generation** | ReportLab |
| **Containerisation** | Docker Compose |
| **Deployment** | Railway |

---

## Getting Started

### Prerequisites
- Docker + Docker Compose
- A Google Gemini API key (free tier at [aistudio.google.com](https://aistudio.google.com))
- (Optional) Gmail App Password for parent invite emails

### 1. Clone & configure

```bash
git clone https://github.com/YOUR_USERNAME/EduTrace.git
cd EduTrace
```

Create `backend/.env`:

```env
DATABASE_URL=postgresql://edutrace:edutrace@db:5432/edutrace
REDIS_URL=redis://redis:6379/0
SECRET_KEY=your-secret-key-here
GOOGLE_API_KEY=your-gemini-api-key

# Optional — Gmail SMTP for parent invite emails
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your@gmail.com
SMTP_PASSWORD=your-16-char-app-password
SMTP_FROM=your@gmail.com
APP_URL=http://localhost:3000
```

### 2. Build and run

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- API docs: http://localhost:8000/docs

### 3. Seed demo data

```bash
docker compose exec backend python scripts/seed_demo.py
```

This creates:
- **Teacher login**: `demo@edutrace.app` / `demo1234`
- Class "Year 8 Maths" with 7 students
- 3 weeks of assignments + gap profiles
- 4 student clusters with shared root causes
- AI-generated exercises for each gap
- 2 pre-approved parent reports (downloadable as PDF)

---

## Project Structure

```
EduTrace/
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routers (auth, dashboard, assignments, reports, chat)
│   │   ├── graph/         # Knowledge graphs (maths 33 nodes, literacy 20 nodes)
│   │   ├── ml/            # Gemini-powered ML (diagnosis, tagging, exercises, reports, chat RAG)
│   │   ├── models/        # SQLAlchemy ORM models
│   │   └── tasks.py       # Celery async tasks
│   ├── scripts/
│   │   └── seed_demo.py   # Demo data seeder
│   └── Procfile           # Railway / Heroku process file
├── frontend/
│   ├── src/
│   │   ├── pages/         # TeacherDashboard, StudentDetail, Login, ParentView
│   │   ├── components/    # Heatmap, ChatPanel, ReportView, StudentCard
│   │   └── api/client.js  # Axios API client
│   └── Dockerfile.prod    # Production build for Railway
├── docs/screenshots/      # App screenshots
├── docker-compose.yml
├── railway.toml
└── README.md
```

---

## Pipeline Overview

```
PDF Upload (CF1)
    └─ pdfplumber → Gemini extracts questions → concept tagging → teacher review

Student Response (CF2)
    └─ Gemini diagnosis → gap profile → GNN root cause → KMeans clustering

Teacher Dashboard (CF3)
    └─ heatmap · cluster view · exercise assignment · report generation

Parent Report (CF4)
    └─ Gemini draft → teacher approval → PDF download → parent email
```

---

## Deployment (Railway)

1. Create a new Railway project
2. Add **PostgreSQL** and **Redis** plugins
3. Create two services from this repo:
   - **backend**: root dir `./backend`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **worker**: root dir `./backend`, start command `celery -A app.tasks worker --loglevel=info`
   - **frontend**: root dir `./frontend`, uses `Dockerfile.prod`
4. Set environment variables (see `railway.toml` for the full list)

---

## License

MIT
