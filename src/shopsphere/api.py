from __future__ import annotations

import asyncio
import os
import time
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError

from shopsphere.agent_core import create_agent
from shopsphere.guardrails import validate_user_input
from shopsphere.deep_agent import build_deep_agent
from shopsphere.multi_agent import orchestrate
from shopsphere.tools import apply_coupon, get_order_status, get_store_hours, search_products

load_dotenv()

app = FastAPI(title="ShopSphere API", version="1.0.0")

_SESSIONS: dict[str, list[dict[str, str]]] = {}


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Professional error response formatting."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": True,
            "status_code": exc.status_code,
            "message": exc.detail,
            "path": str(request.url.path),
        },
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch-all for unhandled exceptions."""
    error_msg = "An unexpected error occurred. Please try again later."
    status_code = 500
    
    if "TAVILY_API_KEY" in str(exc) or "Tavily" in str(exc):
        error_msg = "Search service temporarily unavailable. Please try again."
        status_code = 503
    elif "GOOGLE_API_KEY" in str(exc) or "GoogleGenerativeAI" in str(exc):
        error_msg = "AI service temporarily unavailable. Please try again."
        status_code = 503
    
    return JSONResponse(
        status_code=status_code,
        content={
            "error": True,
            "status_code": status_code,
            "message": error_msg,
            "path": str(request.url.path),
        },
    )


def _build_basic_agent() -> Any:
    return create_agent([search_products, get_order_status, apply_coupon, get_store_hours], llm=None)


def _build_deep_agent() -> Any:
    return build_deep_agent(
        tools=[search_products, get_order_status, apply_coupon, get_store_hours],
        max_results=3,
        include_domains=["retailnews.com", "sneakerinsider.com"],
        exclude_domains=["reddit.com"],
    )


def _extract_response_text(result: Any) -> str:
    """Normalize different agent return shapes into plain assistant text."""
    if isinstance(result, str):
        return result
    if not isinstance(result, dict):
        return str(result)

    direct = result.get("response")
    if isinstance(direct, str) and direct.strip() and direct.strip().lower() != "none":
        return direct

    nested_result = result.get("result")
    if isinstance(nested_result, dict):
        nested_response = nested_result.get("response")
        if isinstance(nested_response, str) and nested_response.strip():
            return nested_response

    return "I could not generate a response for that request."


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "google_key_loaded": bool(os.getenv("GOOGLE_API_KEY")),
        "tavily_key_loaded": bool(os.getenv("TAVILY_API_KEY")),
        "sessions": len(_SESSIONS),
    }


@app.post("/chat")
def chat(payload: dict[str, Any]) -> dict[str, Any]:
    query = str(payload.get("query", "")).strip()
    mode = str(payload.get("mode", "auto")).strip().lower()
    session_id = str(payload.get("session_id", "demo"))
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    blocked = validate_user_input(query)
    if blocked:
        return {
            "session_id": session_id,
            "mode": mode,
            "agent_used": "guardrail",
            "response": blocked.message,
            "result": {
                "guardrail": True,
                "code": blocked.code,
                "response": blocked.message,
                "trace": [{"guardrail": blocked.code}],
            },
            "history": _SESSIONS.get(session_id, []),
            "processing_time_ms": 0,
        }

    started = time.time()
    if mode not in {"auto", "basic", "deep", "orchestrator"}:
        raise HTTPException(status_code=400, detail="mode must be auto|basic|deep|orchestrator")

    try:
        if mode == "basic":
            result = _build_basic_agent()(query)
            agent_used = "basic"
        elif mode == "deep":
            result = _build_deep_agent()(query)
            agent_used = "deep"
        elif mode == "orchestrator":
            result = orchestrate(query)
            agent_used = str(result.get("agent_used", "orchestrator"))
        else:
            lowered = query.lower()
            if "trending" in lowered or "right now" in lowered:
                result = _build_deep_agent()(query)
                agent_used = "deep"
            elif any(k in lowered for k in ["order", "return", "track", "shipment", "inventory", "purchase", "history"]):
                result = orchestrate(query)
                agent_used = str(result.get("agent_used", "orchestrator"))
            else:
                result = _build_basic_agent()(query)
                agent_used = "basic"
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid input: {str(exc)}") from exc
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=f"Missing required parameter: {str(exc)}") from exc
    except Exception as exc:
        error_msg = str(exc)
        # Clean error message to hide internal details
        if "'" in error_msg:
            # Hide function names and technical details
            clean_msg = "Unable to process this request. Please try rephrasing or select a specific mode."
        else:
            clean_msg = error_msg if len(error_msg) < 100 else "An error occurred processing your request."
        
        status_code = 500
        if "API" in error_msg or "api" in error_msg:
            status_code = 502
        raise HTTPException(status_code=status_code, detail=clean_msg) from exc

    response_text = _extract_response_text(result)
    _SESSIONS.setdefault(session_id, []).append({"role": "user", "content": query})
    _SESSIONS[session_id].append({"role": "assistant", "content": response_text})

    return {
        "session_id": session_id,
        "mode": mode,
        "agent_used": agent_used,
        "response": response_text,
        "result": result,
        "history": _SESSIONS[session_id],
        "processing_time_ms": int((time.time() - started) * 1000),
    }


@app.post("/chat/stream")
async def chat_stream(payload: dict[str, Any]) -> StreamingResponse:
    """Stream chat response with Server-Sent Events format."""
    query = str(payload.get("query", "")).strip()
    mode = str(payload.get("mode", "auto")).strip().lower()
    session_id = str(payload.get("session_id", "demo"))
    
    if not query:
        raise HTTPException(status_code=400, detail="query is required")

    if mode not in {"auto", "basic", "deep", "orchestrator"}:
        raise HTTPException(status_code=400, detail="mode must be auto|basic|deep|orchestrator")

    async def generate():
        try:
            blocked = validate_user_input(query)
            if blocked:
                response_text = blocked.message
                for chunk in response_text:
                    yield f"data: {chunk}\n\n"
                    await asyncio.sleep(0.01)
                yield "data: [DONE]\n\n"
                return

            # Execute agent based on mode
            if mode == "basic":
                result = _build_basic_agent()(query)
            elif mode == "deep":
                result = _build_deep_agent()(query)
            elif mode == "orchestrator":
                result = orchestrate(query)
            else:
                lowered = query.lower()
                if "trending" in lowered or "right now" in lowered:
                    result = _build_deep_agent()(query)
                elif any(k in lowered for k in ["order", "return", "track", "shipment", "inventory"]):
                    result = orchestrate(query)
                else:
                    result = _build_basic_agent()(query)
            
            response_text = _extract_response_text(result)
            
            # Stream response character by character with small delays for visual effect
            for chunk in response_text:
                yield f"data: {chunk}\n\n"
                await asyncio.sleep(0.01)  # Small delay for streaming effect
            
            # Send final marker
            yield "data: [DONE]\n\n"
            
            # Store in session history
            _SESSIONS.setdefault(session_id, []).append({"role": "user", "content": query})
            _SESSIONS[session_id].append({"role": "assistant", "content": response_text})
            
        except Exception as exc:
            error_msg = str(exc)
            yield f"data: ERROR: {error_msg}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
