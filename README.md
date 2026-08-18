# AI-Powered Crowd Monitoring & Safety Assistant

Real-time crowd detection, density risk analysis, RL-based recommendations, RAG-grounded safety knowledge, and LLM safety briefings.

## Architecture

```
Video / Camera
      ↓
Crowd Detection (YOLOv8)
      ↓
Density + Risk Analysis
      ↓
RL Recommendation (Q-Learning)
      ↓
RAG Knowledge System
      ↓
LLM Safety Analysis
      ↓
FastAPI (minimal) → React Dashboard
```

## Modules

| # | Module | File |
|---|--------|------|
| 1 | Crowd Detection | `backend/ml/detection.py` |
| 2 | Density & Risk | `backend/ml/density_risk.py` |
| 3 | RL Recommendation | `backend/ml/rl_agent.py` |
| 4 | RAG Knowledge | `backend/ml/rag/rag_system.py` |
| 5 | LLM Safety Analysis | `backend/ml/llm_analysis.py` |
| 6 | FastAPI (simple) | `backend/main.py` |
| 7 | React Dashboard | `frontend/` |

## Quick Start

### Backend

```bash
cd backend
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r requirements.txt
python -m ml.rl_agent        # Train RL Q-table (first run)
uvicorn main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**

## API Endpoints (minimal)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/demo` | Full pipeline demo (simulated data) |
| POST | `/api/analyze/demo?zone=Gate 2` | Demo with zone selection |
| POST | `/api/analyze` | Upload image → full pipeline |
| GET | `/api/rag/query?q=...` | RAG search |
| POST | `/api/rl/train` | Retrain RL agent |
| GET | `/api/zones` | Zone configuration |

## Optional: LLM API

Set environment variables for real LLM responses (otherwise rule-based fallback is used):

```bash
set OPENAI_API_KEY=sk-...
# OR
set GROQ_API_KEY=gsk_...
set LLM_MODEL=llama-3.1-8b-instant
```

## Demo Flow

1. Start backend + frontend
2. Dashboard loads demo: **180 people, 87% density, HIGH risk**
3. RL recommends **REDIRECT**
4. RAG retrieves evacuation + crowd management procedures
5. AI Safety Analysis shows summary + immediate actions
6. Upload a crowd image to test YOLO detection

## Interview Talking Points

- **Edge AI**: YOLOv8 person detection with zone-based counting
- **Structured risk**: Explainable density thresholds (LOW/MEDIUM/HIGH/CRITICAL)
- **RL for decision support**: Q-learning with human-in-the-loop actions
- **RAG grounding**: Safety LLM responses backed by procedure documents
- **Full pipeline**: CV → analytics → RL → RAG → LLM in one system
