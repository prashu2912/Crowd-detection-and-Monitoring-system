"""Minimal FastAPI backend — wires pipeline to HTTP."""

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from ml.pipeline import get_pipeline
from ml.rag.rag_system import get_rag
from ml.rl_agent import train_agent

app = FastAPI(title="Crowd Safety Assistant", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"status": "ok", "message": "Crowd Safety Assistant API"}


@app.get("/api/demo")
def demo():
    return get_pipeline().run_demo()


@app.post("/api/analyze")
async def analyze(file: UploadFile = File(...), zone: str = "Gate 2"):
    import cv2
    import numpy as np

    contents = await file.read()
    arr = np.frombuffer(contents, np.uint8)
    frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if frame is None:
        return {"error": "Invalid image"}
    result = get_pipeline().run_on_frame(frame, zone=zone if zone else None)
    result["scan_time"] = __import__("datetime").datetime.now().isoformat()
    return result


@app.post("/api/analyze/demo")
def analyze_demo(zone: str = "Gate 2"):
    return get_pipeline().run_demo(zone=zone)


@app.get("/api/rag/query")
def rag_query(q: str):
    rag = get_rag()
    rag.initialize()
    chunks = rag.query(q, top_k=3)
    return [{"content": c.content, "source": c.source, "score": c.score} for c in chunks]


@app.post("/api/rl/train")
def rl_train():
    agent = train_agent()
    return {"states": len(agent.q_table), "message": "RL agent trained and saved"}


@app.get("/api/zones")
def zones():
    import json
    from pathlib import Path

    path = Path(__file__).parent / "config" / "zones.json"
    return json.loads(path.read_text())
