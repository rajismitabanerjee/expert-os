# 🚀 ExpertOS — The $15/hr Expert

### Turning complex paperwork into clear, evidence-backed action.

<p align="center">
  <strong>An AI-powered, Human-in-the-Loop workspace for specialized administrative work.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/AI-Human--in--the--Loop-7657D5?style=for-the-badge" alt="Human in the Loop" />
  <img src="https://img.shields.io/badge/Category-LLM%20Apps-2563EB?style=for-the-badge" alt="LLM Apps" />
  <img src="https://img.shields.io/badge/Frontend-Next.js-black?style=for-the-badge&logo=next.js" alt="Next.js" />
  <img src="https://img.shields.io/badge/Language-TypeScript-3178C6?style=for-the-badge&logo=typescript" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Authentication-Clerk-6C47FF?style=for-the-badge" alt="Clerk" />
  <img src="https://img.shields.io/badge/LLM%20Gateway-OpenRouter-6467F2?style=for-the-badge" alt="OpenRouter" />
</p>

---

## ✨ What is ExpertOS?

Imagine a clinic administrator who needs to appeal an insurance denial, a small-business employee responding to a tax notice, or a support agent handling a complicated technical issue.

They may not have the specialist knowledge required to interpret dense documents, identify relevant rules, and prepare a professional response.

**ExpertOS aims to bridge that expertise gap.**

It is an AI-powered workspace that takes two important inputs:

- 📘 **Rulebook:** The policy, regulation, or documentation that defines the rules.
- 📄 **Case File:** The actual claim, notice, or support issue that needs attention.

It is designed to analyze the documents, retrieve relevant information, generate an evidence-backed response, identify potential risks, and guide the user through a human review process.

> **Our vision:** Make specialized knowledge more accessible without taking important decisions away from people.

---

## 🎯 The Problem We're Solving

Specialized administrative work is often slow, expensive, and difficult because it requires knowledge that ordinary workers may not have.

| Challenge | What happens |
|---|---|
| Complex documentation | Workers struggle to understand dense policies and regulations |
| Expertise bottleneck | Routine tasks require expensive specialists |
| Time-consuming research | Finding relevant rules and evidence takes time |
| Risk of incorrect responses | Unsupported or incomplete answers can lead to rejection |
| Fragmented workflows | Documents, drafts, and checklists are scattered across tools |

### 💡 Our Approach

ExpertOS brings document understanding, AI-assisted drafting, risk review, and human approval into one workspace.

---

## 🧠 How ExpertOS Works

<p align="center">
  <strong>From complex documents to informed action.</strong>
</p>

```mermaid
flowchart TD
    A([👤 User]) --> B[Select Domain]
    B --> C[Upload Rulebook PDF]
    B --> D[Upload Case File PDF]
    C --> E[Document Processing]
    D --> E
    E --> F[AI Analysis & Retrieval]
    F --> G[Generate Structured Response]
    G --> H[Evidence-backed Draft]
    G --> I[Risk Check / Opposing Agent]
    G --> J[Action Plan Checklist]
    H --> K[Human Review Workspace]
    I --> K
    J --> K
    K --> L{Manager Review Needed?}
    L -->|Yes| M[Manager Approval]
    L -->|No| N[User Final Review]
    M --> N
    N --> O[Copy / Export / Execute Manually]
```

### The User Journey

| Step | What happens |
|---|---|
| 01 — Select | Choose Medical, Tax, or Tech |
| 02 — Upload | Add the Rulebook and Case File |
| 03 — Process | Documents are parsed and analyzed |
| 04 — Generate | AI prepares a structured response |
| 05 — Review | Inspect citations, risk, tone, and checklist |
| 06 — Approve | Escalated cases can go through manager review |
| 07 — Execute | The user takes the final action manually |

---

## 🌟 Core Features

### 1. Multi-Domain Intelligence

One workspace for different administrative workflows.

- 🏥 **Medical:** Insurance claims, coverage denials, and medical insurance appeals.
- 📊 **Tax:** Tax notices, regulatory documents, and formal responses.
- 💻 **Tech Support:** Technical support cases and complex troubleshooting documentation.

### 2. Split-Screen Document Workspace

A unified interface keeps the original evidence and AI-generated response together.

- PDF viewer with page navigation and zoom.
- Interactive draft editor.
- Side-by-side document review.
- Citation and evidence inspection.

### 3. Evidence-Based Draft Generation

Generate professional responses grounded in the uploaded source material.

The intended AI pipeline uses Retrieval-Augmented Generation (RAG) to retrieve relevant information and connect the case to the applicable rules.

### 4. Evidence & Citation Review

Citations are associated with source-page information so users can inspect the evidence supporting important statements.

### 5. ⚖️ The Opposing Agent

A secondary review step evaluates the proposed response from the perspective of a strict reviewer, such as an insurance adjuster or tax auditor.

It identifies weaknesses and potential reasons for rejection before the user relies on the draft.

### 6. 🗣️ Explain Like I'm 5 (ELI5)

Complex terminology can be explained in simple, understandable language, helping non-specialists make sense of difficult documents.

### 7. 🎚️ Tone Adjustment

A tone control is designed to adjust the language of a draft, from polite to firm, while maintaining a professional style.

### 8. ✅ Action Plan Checklist

Converts analysis into practical next steps, such as attaching supporting documents, signing forms, or completing required actions.

### 9. 👥 Human-in-the-Loop Manager Approval

Cases requiring additional review can be escalated to a manager.

The workflow is designed around human review and approval rather than autonomous execution.

### 10. 🔐 Authentication & Draft Controls

- Clerk-based authentication.
- Editable drafts.
- Copy controls.
- Browser-local draft saving.

### 11. 📣 Bitsbee Hooks — Share Success Story

A social-sharing interaction demonstrates the intended workflow for sharing successful appeals through Bitsbee Hooks.

The current frontend demonstration simulates the sharing result; a successful toast does not establish that a live Instagram publication occurred.

---

## 🏆 What Makes ExpertOS Different?

ExpertOS is designed to go beyond ordinary prompt-and-response AI.

Its focus is on **evidence, explainability, critical review, and human control**.

```mermaid
flowchart LR
    A[Document Understanding] --> B[Evidence Retrieval]
    B --> C[AI Draft Generation]
    C --> D[Opposing Agent Review]
    D --> E[Human Approval]
    E --> F[Actionable Output]
```

| Innovation | Value |
|---|---|
| Rulebook + Case File | Connects a real case to the rules that govern it |
| Evidence-backed drafting | Makes important statements easier to verify |
| Opposing Agent | Challenges the response before use |
| ELI5 explanations | Makes complex information accessible |
| Multi-domain support | One workspace for multiple workflows |
| Human approval | Keeps decisions with people |
| Action Plan | Turns analysis into practical next steps |

**The key idea:** Moving from AI-generated answers to an evidence-backed, reviewable workflow.

---

## 🏗️ System Architecture

ExpertOS follows a modular architecture that separates the frontend, backend, AI processing, and automation layers.

```mermaid
flowchart TB
    U[User] --> FE[Next.js Frontend]
    FE --> AUTH[Clerk Authentication]
    FE --> API[FastAPI Backend]
    API --> DB[(PostgreSQL / Supabase)]
    API --> N8N[n8n Workflow Orchestration]
    N8N --> AI[AI Processing Pipeline]
    AI --> PARSE[LlamaParse]
    AI --> VECTOR[Pinecone Vector Database]
    AI --> ROUTER[OpenRouter LLM Gateway]
    AI --> OLO[Olostep]
    API --> CR[Crustdata]
    N8N --> OPS[Bitsbee Ops]
    FE --> HOOKS[Bitsbee Hooks]
    FE --> TREE[Bitsbee Tree]
```

### Architecture Layers

| Layer | Responsibility |
|---|---|
| Frontend | Authentication, uploads, PDF viewing, drafting, review |
| Backend | API endpoints, document handling, data storage |
| AI Pipeline | Parsing, retrieval, prompting, structured generation |
| LLM Gateway | Routes model requests through OpenRouter |
| Automation | Workflow orchestration and notifications |
| External Services | Sponsor-powered data, sharing, testing, and deployment |

---

## 🛠️ Technology Stack

<p align="center">
  <img src="https://img.shields.io/badge/Next.js-000000?style=flat-square&logo=next.js&logoColor=white" alt="Next.js" />
  <img src="https://img.shields.io/badge/React-20232A?style=flat-square&logo=react&logoColor=61DAFB" alt="React" />
  <img src="https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Python-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/OpenRouter-6467F2?style=flat-square&logo=openrouter&logoColor=white" alt="OpenRouter" />
  <img src="https://img.shields.io/badge/n8n-EA4B71?style=flat-square&logo=n8n&logoColor=white" alt="n8n" />
</p>

| Component | Technology |
|---|---|
| Frontend | Next.js, React, TypeScript |
| Styling | CSS Modules / Tailwind CSS |
| PDF Viewing | React-PDF / PDF rendering |
| Authentication | Clerk |
| Backend | Python, FastAPI |
| Database | PostgreSQL / Supabase |
| LLM Access | OpenRouter |
| Document Parsing | LlamaParse |
| Vector Search | Pinecone |
| Automation | n8n |
| Web Scraping | Olostep |
| Business Enrichment | Crustdata |
| API Testing | Keploy |
| Social Sharing | Bitsbee Hooks |
| Alerts | Bitsbee Ops |
| Landing Page | Bitsbee Tree |
| Deployment Target | Vercel |

*The exact underlying model used through OpenRouter should be documented once confirmed by the AI team.*

---

## 🤝 Sponsor Integrations

The project architecture assigns sponsor technologies to specific stages of the workflow.

| Sponsor | Intended integration | Owner |
|---|---|---|
| Olostep | Live rulebook information collection | Member 4 |
| n8n | Workflow orchestration | Member 2 |
| Crustdata | Business data enrichment | Member 3 |
| Keploy | API traffic recording and regression testing | Member 2 |
| Bitsbee Ops | High-risk case alerts | Member 2 |
| Bitsbee Hooks | Social sharing of success stories | Member 1 |
| Bitsbee Tree | Public project landing page | Member 1 |

---

## 📦 Shared API Contract

To keep the frontend, backend, and AI components compatible, ExpertOS follows an agreed JSON response structure.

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

> ⚠️ **Important:** The agreed JSON keys must not be changed. All project components depend on this shared contract.

---

## 👨‍💻 Team & Responsibilities

Built by a four-member team with independent development responsibilities.

| Member | Role | Focus |
|---|---|---|
| M1 | Lead Frontend & UI Engineer | Workspace, PDF viewer, draft editor, manager dashboard, authentication, Bitsbee Hooks |
| M2 | Full-Stack & Automation Engineer | Tone Slider, ELI5, n8n, Bitsbee Ops, Keploy |
| M3 | Backend & Data Engineer | FastAPI, database, API endpoints, Crustdata |
| M4 | AI & Scraping Engineer | RAG, LlamaParse, Pinecone, prompting, OpenRouter, Olostep |

---

## 📁 Project Structure

```text
expert-os/
│
├── frontend/
│   ├── app/
│   │   ├── workspace/
│   │   │   └── manager/
│   │   ├── sign-in/
│   │   └── sign-up/
│   │
│   ├── components/
│   │   └── expertos/
│   │
│   └── package.json
│
├── backend/
│   └── ...
│
├── n8n_workflows/
│   └── ...
│
├── docs/
│   └── ...
│
├── .env.example
├── .gitignore
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites

- Node.js
- npm
- Git
- Clerk account and frontend environment credentials

### 1. Clone the repository

```bash
git clone https://github.com/rajismitabanerjee/expert-os.git
cd expert-os
```

### 2. Navigate to the frontend

```bash
cd frontend
```

### 3. Install dependencies

```bash
npm install
```

### 4. Configure environment variables

Create `frontend/.env.local` and configure the required Clerk credentials and other frontend environment variables.

**Never commit `.env.local` or expose secret API keys.**

### 5. Start the development server

```bash
npm run dev
```

### 6. Open the application

```text
http://localhost:3000
```

### Backend & AI Setup

The complete architecture also requires the FastAPI backend, database, AI services, and n8n workflows. Their dependencies, credentials, and service configurations must be set up by the respective maintainers.

---

## 🧪 Demo & Implementation Status

The current frontend supports an interactive demonstration of the ExpertOS workflow using sample data.

Some functionality may use simulated or browser-local behaviour rather than live external services.

| Area | Current distinction |
|---|---|
| Frontend workspace | Interactive frontend demonstration |
| Authentication | Clerk-based authentication |
| Draft saving | Browser-local demo behaviour |
| Sample analysis | Demo/sample data where configured |
| Bitsbee Hooks | Simulated sharing confirmation |
| Backend / AI | Requires configured team services for end-to-end operation |
| External integrations | Must be verified individually before being described as live |

The full workflow depends on the corresponding backend, AI, database, and sponsor services being configured and connected.

---

## 🔮 Future Scope

- Expanded domain and document support.
- Improved citation extraction and source verification.
- Stronger document-grounded risk analysis.
- Persistent case history and collaboration.
- Advanced manager review and escalation.
- Expanded automation and external integrations.
- Production-grade monitoring, security, and deployment.

---

## 🔐 Human Control & Responsible Use

ExpertOS is designed as an assistive system, not an autonomous decision-maker.

- AI-generated drafts should be reviewed before use.
- Source documents should be checked when verifying important claims.
- Sensitive information should be handled securely.
- Important actions remain under human control.
- The application does not automatically submit appeals, contact authorities, or execute external actions.

---

## 🌍 Our Vision

We believe access to specialized knowledge should not be limited by job title or professional credentials.

ExpertOS combines AI, document intelligence, evidence retrieval, critical review, and human approval to help everyday workers approach complex administrative tasks with greater clarity and confidence.

<p align="center">
  <strong>ExpertOS — The $15/hr Expert.</strong>
  <br />
  <em>Less time decoding paperwork. More time making informed decisions.</em>
</p>

---

<p align="center">
  Built with purpose by the ExpertOS team ❤️
</p>