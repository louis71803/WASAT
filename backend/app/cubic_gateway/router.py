"""FastAPI router for /ws/cubic WebSocket and /api/v1/cubic/* status/simulation endpoints."""

from typing import Any, Literal

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field

from app.cubic_gateway.hub import cubic_hub
from app.cubic_gateway.protocol import ServerStateUpdate

router = APIRouter(tags=["cubic"])


class CubicStatusResponse(BaseModel):
    """Response model for GET /api/v1/cubic/status."""

    current_state: Literal["IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY", "BREAK_COMPANION"]
    connected_count: int
    terminals: list[dict[str, Any]]
    last_snapshot: ServerStateUpdate


class CubicSimulateRequest(BaseModel):
    """Payload for POST /api/v1/cubic/simulate to manually test states on terminals."""

    state: Literal["IDLE", "FINANCE_POPUP", "POMODORO", "AGENT_NOTIFY", "BREAK_COMPANION"] = "IDLE"
    title: str = Field(default="測試標題", description="Title for finance/pomodoro/notify")
    message: str = Field(default="這是一則來自控制台的終端測試訊息。", description="Notify message")
    amount: float = Field(default=280.0, description="Simulated transaction amount")
    category: str = Field(default="餐飲", description="Simulated category")
    ttl_sec: int = Field(default=12, ge=0, le=120)


@router.get("/api/v1/cubic/status", response_model=CubicStatusResponse)
async def get_cubic_status() -> CubicStatusResponse:
    """Return connected terminals (virtual + hardware) and current display state."""
    snapshot = cubic_hub.state_machine.get_current_snapshot()
    return CubicStatusResponse(
        current_state=cubic_hub.state_machine.current_state,
        connected_count=cubic_hub.connected_count,
        terminals=cubic_hub.list_terminals(),
        last_snapshot=snapshot,
    )


@router.post("/api/v1/cubic/simulate", response_model=ServerStateUpdate)
async def simulate_cubic_state(req: CubicSimulateRequest) -> ServerStateUpdate:
    """Manually trigger a display state update across all connected terminals."""
    sm = cubic_hub.state_machine
    if req.state == "FINANCE_POPUP":
        update = sm.to_finance_popup(
            title=req.title,
            amount=req.amount,
            category=req.category,
            today_spent=req.amount,
            month_budget=15000.0,
            month_remaining=15000.0 - req.amount,
            top_categories=[
                {"name": req.category, "amount": req.amount, "pct": 100, "color": "#F97316"}
            ],
            ttl_sec=req.ttl_sec or 12,
        )
    elif req.state == "POMODORO":
        update = sm.to_pomodoro(
            task_title=req.title,
            remaining_sec=1200,
            total_sec=1500,
            progress_pct=20,
            status="running",
        )
    elif req.state == "AGENT_NOTIFY":
        update = sm.to_agent_notify(
            title=req.title,
            message=req.message,
            level="reminder",
            avatar_mood="happy",
            ttl_sec=req.ttl_sec or 15,
        )
    elif req.state == "BREAK_COMPANION":
        update = sm.to_break_companion(
            break_id="brk-sim",
            title=req.title,
            suggestion=req.message,
            duration_sec=20,
            remaining_sec=16,
            progress_pct=20,
            avatar_action="drink_water",
        )
    else:
        update = sm.to_idle()

    await cubic_hub.broadcast(update)
    return update


@router.websocket("/ws/cubic")
async def cubic_websocket_endpoint(websocket: WebSocket) -> None:
    """Bidirectional WebSocket endpoint shared by VirtualCubic and HoloCubic hardware."""
    await cubic_hub.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            if isinstance(data, dict):
                await cubic_hub.handle_client_message(websocket, data)
    except WebSocketDisconnect:
        cubic_hub.disconnect(websocket)
    except (RuntimeError, OSError):
        cubic_hub.disconnect(websocket)
