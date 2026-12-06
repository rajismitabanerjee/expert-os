<<<<<<< HEAD
<<<<<<< HEAD
=======
>>>>>>> b96d8f65fbb3eb469f7c29804f79ca65d13fc234
# ExpertOS — The $15/hr Expert

### Turn complex paperwork into clear, evidence-backed action.

[![Project](https://img.shields.io/badge/Project-ExpertOS-blue)](https://github.com/rajismitabanerjee/expert-os)
[![Status](https://img.shields.io/badge/Status-Hackathon%20Project-orange)]()
[![Frontend](https://img.shields.io/badge/Frontend-Next.js-black)]()
[![Backend](https://img.shields.io/badge/Backend-FastAPI-green)]()
[![AI](https://img.shields.io/badge/AI-OpenRouter-purple)]()

ExpertOS is an AI-powered document assistance platform designed to help non-specialists understand complex paperwork, prepare professional responses, and make informed decisions — without needing to hire an expensive expert for every task.

---

## Overview

People regularly deal with complicated documents such as insurance denials, tax notices, and technical support cases. Understanding these documents and responding correctly can require specialist knowledge, time, and money.

ExpertOS simplifies this process by combining document understanding, AI-assisted drafting, evidence-based citations, and human review in one workspace.

**Our goal:** Make expert-level document assistance more accessible, affordable, and understandable.

## The Problem

- Complex documents are difficult for ordinary users to understand.
- Finding the correct rules and supporting evidence takes time.
- Professional assistance can be expensive.
- Incorrect or incomplete responses can lead to rejected claims or missed opportunities.
- Users often do not know what action to take next.

## Our Solution

ExpertOS provides a guided workflow that helps users:

1. Upload a rulebook and a case-related document.
2. Extract and understand relevant information.
3. Identify supporting rules and evidence.
4. Generate a professional response with citations.
5. Review possible risks and opposing arguments.
6. Understand technical language through simplified explanations.
7. Follow an actionable checklist.
8. Submit the draft for human review when required.

**ExpertOS assists decision-making; it does not replace human judgment.**

---

## How ExpertOS Works

```mermaid
flowchart TD
    A[User opens ExpertOS] --> B[Upload Rulebook]
    B --> C[Upload Case File]
    C --> D[Document Processing]
    D --> E[Retrieve Relevant Rules]
    E --> F[AI Draft Generation]
    F --> G[Evidence and Citation Review]
    G --> H[Opposing Agent Risk Check]
    H --> I[ELI5 Explanation and Action Plan]
    I --> J[Human Review]
    J --> K[Approve or Request Changes]
    K --> L[Final User Decision]
```

## Core Features

### 1. Multi-Domain Document Assistance

ExpertOS is designed around three initial use cases:

- **Medical Claims:** Understand insurance denials and prepare appeal drafts.
- **Tax Notices:** Understand tax-related notices and organize responses.
- **Tech Support:** Understand technical issues and prepare structured support responses.

### 2. Split-Screen Workspace

A unified workspace allows users to view their source documents and work on AI-generated drafts side by side.

- PDF document viewing.
- Draft editing.
- Document navigation and zoom.
- Citation references.
- Risk review and action checklist.

### 3. Evidence-Based Citations

The platform is designed to connect generated responses with relevant supporting information from uploaded documents.

This helps users understand where important statements come from and verify the supporting evidence.

### 4. Opposing Agent / Risk Check

An additional review step examines the generated response for possible weaknesses, missing information, and arguments that could be raised against it.

### 5. ELI5 Explanation

Complex terminology and specialist language can be difficult to understand.

The ELI5 feature aims to explain important concepts in simpler, more accessible language.

### 6. Tone Slider

Users can adjust the tone of their draft to suit the situation, such as making a response more formal, direct, or professional.

### 7. Action Plan Checklist

ExpertOS provides a structured checklist of supporting documents and next steps that may be needed before a response is finalized.

### 8. Human-in-the-Loop Review

Cases requiring additional review can be sent to a manager for approval or rejection with feedback.

### 9. Authentication

Clerk authentication is used for user sign-in and access to the application.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | CSS Modules, Tailwind CSS |
| Authentication | Clerk |
| Backend | Python, FastAPI |
| Database | PostgreSQL, PostGIS |
| Real-time Communication | WebSockets |
| AI Model Access | OpenRouter |
| Document Processing | LlamaParse |
| Vector Search | Pinecone |
| Automation | n8n |
| Deployment | Vercel |

*The final deployed configuration may differ as integrations are completed.*

## System Architecture

```mermaid
flowchart TD
    U[User] --> FE[Next.js Frontend]
    FE --> AUTH[Clerk Authentication]
    FE --> API[FastAPI Backend]
    API --> DB[(PostgreSQL)]
    API --> DOC[Document Processing]
    DOC --> PARSE[LlamaParse]
    DOC --> VECTOR[Pinecone Vector Search]
    API --> AI[OpenRouter LLM Gateway]
    AI --> DRAFT[Draft Generation]
    AI --> RISK[Risk Analysis]
    API --> AUTO[n8n Automation]
    DRAFT --> FE
    RISK --> FE
```

---

## AI and Sponsor Integrations

The project explores the use of sponsor tools and external services to support document processing, AI workflows, automation, testing, and deployment.

| Tool | Intended Role |
|---|---|
| OpenRouter | LLM access and model routing |
| LlamaParse | Document parsing |
| Pinecone | Vector storage and retrieval |
| Olostep | Web research and information retrieval |
| Crustdata | External data integration |
| n8n | Workflow automation |
| Keploy | API testing |
| Bitsbee Hooks | Social sharing workflow demonstration |
| Bitsbee Tree | Project/profile presence |
| Vercel | Frontend deployment |

*Integration availability depends on the final project configuration and credentials.*

---

## Shared API Response Structure

The frontend and backend use a shared JSON response contract. The key names should remain consistent across integrations.

```json
{
  "domain": "medical",
  "draft_letter": "Dear Insurance Company...",
  "citations": [
    {
      "page": 4,
      "text": "Section 4b states..."
    }
  ],
  "checklist": [
    "Attach doctor note",
    "Sign here"
  ],
  "risk_check": "The adjuster might reject this because..."
}
```

This structure helps keep communication between the frontend, backend, and AI workflow consistent.

---

## Repository Structure

```text
expert-os/
│
├── frontend/
│   ├── app/
│   ├── components/
│   ├── public/
│   └── ...
│
├── backend/
│   └── ...
│
├── docs/
│
├── n8n_workflows/
│
├── .env.example
├── .gitignore
└── README.md
```

---

## Getting Started

### Prerequisites

Make sure you have the following installed:

- Node.js and npm
- Python 3.10+
- Git

### 1. Clone the Repository

```bash
git clone https://github.com/rajismitabanerjee/expert-os.git
cd expert-os
```

### 2. Set Up the Frontend

```bash
cd frontend
npm install
npm run dev
```

The frontend development server should be available at:

```text
http://localhost:3000
```

### 3. Set Up the Backend

Open another terminal:

```bash
cd backend
```

Create and activate a Python virtual environment:

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

Install the backend dependencies if a `requirements.txt` file is available:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The backend should be available at:

```text
http://localhost:8000
```

API documentation is available at `http://localhost:8000/docs`, and the health
check is at `http://localhost:8000/health`. The main document endpoints are
`POST /api/v1/upload` and `POST /api/v1/analyze`.

*Follow the actual backend configuration and environment variables provided by the team.*

### 4. Environment Variables

Refer to `.env.example` for the required configuration.

Create your local environment file and add the appropriate credentials.

**Never commit `.env` or `.env.local` files, API keys, or secret credentials to GitHub.**

---

## Team and Responsibilities

ExpertOS is developed by a four-member team.

| Member | Responsibility |
|---|---|
| Member 1 | Lead Frontend Engineering, UI/UX, Workspace, PDF Viewer, Manager Dashboard, Authentication |
| Member 2 | Full-stack Integration, Automation UI, n8n automation and webhooks, and Sponsor Integrations |
| Member 3 | Backend Engineering, FastAPI, Database and API Development, and Crustdata |
| Member 4 | AI/RAG Pipeline, Document Processing, Prompt Engineering, OpenRouter Integration, and Olostep |

Coordinate with the responsible member before modifying files assigned to
another member.

---

## Current Project Status

ExpertOS is being developed as a hackathon project.

The frontend includes the main application interface, authentication, workspace, document viewer, draft editor, and manager review experience.

Some workflows and sponsor-related demonstrations use simulated or sample data. Full production-grade AI, backend, and external service integrations depend on the corresponding backend implementation, credentials, and deployment configuration.

The project should therefore be understood as a working prototype rather than a fully deployed production service.

---

## Future Scope

Potential future improvements include:

- More document domains and specialized workflows.
- Improved retrieval accuracy and citation verification.
- Stronger document validation and risk analysis.
- Expanded manager review and collaboration.
- More complete backend and AI integration.
- Production deployment and security improvements.

---

## Our Vision

We believe access to clear, reliable document assistance should not depend on how much someone can afford to pay an expert.

**ExpertOS — Making expert-level assistance more accessible, one document at a time.**

---

*Built as a collaborative hackathon project.*
<<<<<<< HEAD
=======
# expert-os
Expert-Os - The $15/hr Expert
# ExpertOS – The $15/hr Expert

Human-in-the-Loop AI workspace.

## Technology Stack

- Next.js
- Python
- FastAPI
- PostgreSQL / Supabase
- SQLAlchemy
- Crustdata
- n8n
- OpenAI GPT-4o
- Pinecone

## Backend Setup

Navigate to backend:

    cd backend

Create virtual environment:

    python -m venv venv

Activate on Windows:

    venv\Scripts\activate

Install dependencies:

    pip install -r requirements.txt

Configure environment variables in backend/.env.

Start backend:

    uvicorn app.main:app --reload --port 8000

## API Documentation

    http://localhost:8000/docs

## Health Check

    http://localhost:8000/health

## API Endpoints

POST /api/v1/upload/

POST /api/v1/analyze/

## Development Rules

- Member 3 owns backend API, database and Crustdata.
- Member 2 owns n8n automation and webhooks.
- Member 4 owns AI pipeline and Olostep.
- Member 1 owns frontend.

Never modify another member's assigned files
without coordination.

Never commit API keys or .env files.
>>>>>>> feat/automation-ui
=======
>>>>>>> b96d8f65fbb3eb469f7c29804f79ca65d13fc234
