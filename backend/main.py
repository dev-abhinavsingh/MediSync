import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import os
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from backend.database import init_db
from backend.routes import auth, dashboard, workflows
from backend.agents.message_bus import message_bus

app = FastAPI(
    title="Medisync - Hospital AI Operations Agent System",
    description="Backend API and Agent Orchestration Service for Medisync",
    version="1.0.0"
)

# CORS middleware config for frontend dashboard connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For local sandbox/development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(workflows.router)

@app.get("/", response_class=HTMLResponse)
def read_index():
    static_path = os.path.join(os.path.dirname(__file__), "static", "index.html")
    with open(static_path, "r", encoding="utf-8") as f:
        return f.read()

@app.on_event("startup")
def on_startup():
    print("Starting Medisync App...")
    init_db()

@app.get("/api/health")
def health_check():
    return {"status": "healthy", "service": "medisync"}

@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    await message_bus.connect(websocket)
    try:
        while True:
            # Maintain connection alive by listening for messages (e.g. heartbeat pings)
            data = await websocket.receive_text()
            # Respond to a ping with pong
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        message_bus.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        message_bus.disconnect(websocket)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=True)
