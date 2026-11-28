import json
import os
import uuid
from datetime import datetime, timezone

import grpc
import pika
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import access_pb2
import access_pb2_grpc

ACCESS_ADDR = os.getenv("ACCESS_ADDR", "access-service:50051")
RABBIT_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")

app = FastAPI(title="iot-gateway-service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.post("/api/v1/camera/events")
def camera_event(body: dict):
    plate = body.get("plate")
    camera_id = body.get("cameraId", "CAM-ENTRY-1")
    print(f"[iot-gateway] camera event plate={plate} camera={camera_id}")

    with grpc.insecure_channel(ACCESS_ADDR) as channel:
        stub = access_pb2_grpc.AccessServiceStub(channel)
        resp = stub.CheckAccess(access_pb2.CheckAccessRequest(plate=plate, gateId="GATE-IN-01"))

    if resp.accessGranted:
        conn = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
        ch = conn.channel()
        ch.queue_declare(queue="gate.opened", durable=True)
        event = {
            "eventId": str(uuid.uuid4()),
            "eventType": "gate.opened",
            "schemaVersion": 1,
            "occurredAt": datetime.now(timezone.utc).isoformat(),
            "payload": {
                "gateId": "GATE-IN-01",
                "plate": plate,
                "openedAt": datetime.now(timezone.utc).isoformat(),
            },
        }
        ch.basic_publish("", "gate.opened", json.dumps(event),
                         properties=pika.BasicProperties(delivery_mode=2))
        conn.close()

    return {"accessGranted": resp.accessGranted, "message": resp.message}
