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