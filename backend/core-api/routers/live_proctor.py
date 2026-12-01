import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import Dict
import time

from agents.proctor_agent import ProctorAgent

router = APIRouter()
proctor_agent = ProctorAgent()

# Store active connections to track attendance times
active_connections: Dict[str, dict] = {}

@router.websocket("/ws/proctor/{student_id}/{meeting_id}")
async def proctor_websocket(websocket: WebSocket, student_id: str, meeting_id: str):
    await websocket.accept()
    
    # Track connection start time for smart attendance
    active_connections[student_id] = {
        "meeting_id": meeting_id,
        "connected_at": time.time(),
        "total_anomalies": 0
    }
    
    try:
        while True:
            # Receive multimodal data from frontend (Webcam base64 or Chat)
            data = await websocket.receive_json()
            
            payload_type = data.get("type")
            payload_data = data.get("data")
            
            if payload_type == "video_frame":
                # Process the base64 image frame using Gemini Vision
                analysis = await proctor_agent.analyze_vision_frame(payload_data)
                
                # Send the anomaly report back to the frontend
                await websocket.send_json({
                    "type": "proctor_alert",
                    "analysis": analysis
                })
                
                # Record anomalies for post-class reporting
                if "WARNING" in analysis or "CRITICAL" in analysis:
                    active_connections[student_id]["total_anomalies"] += 1

            elif payload_type == "chat_message":
                # Process chat message for toxicity
                analysis = await proctor_agent.analyze_chat_message(payload_data)
                await websocket.send_json({
                    "type": "chat_alert",
                    "analysis": analysis
                })

            # To avoid overloading the API, we can enforce a slight delay here if needed
            await asyncio.sleep(0.1)

    except WebSocketDisconnect:
        # Handle disconnection and calculate attendance duration
        if student_id in active_connections:
            duration = time.time() - active_connections[student_id]["connected_at"]
            print(f"Student {student_id} disconnected. Total time: {duration:.2f}s. Anomalies: {active_connections[student_id]['total_anomalies']}")
            del active_connections[student_id]
