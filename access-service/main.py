import json
import os
import threading
import uuid
from concurrent import futures
from datetime import datetime, timezone

import grpc
import httpx
import pika
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import access_pb2
import access_pb2_grpc
from grpc_client import reserve_spot

PASS_SERVICE = os.getenv("PASS_SERVICE_URL", "http://pass-service:8080")
RABBIT_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")


# ---------- gRPC-сервис (для iot-gateway) ----------
class AccessServicer(access_pb2_grpc.AccessServiceServicer):
    def CheckAccess(self, request, context):
        plate = request.plate
        gate_id = request.gateId

        # 1. REST к pass-service
        try:
            with httpx.Client(timeout=5) as client:
                resp = client.get(f"{PASS_SERVICE}/internal/v1/passes/check", params={"plate": plate})
        except Exception as e:
            context.abort(grpc.StatusCode.UNAVAILABLE, f"pass-service error: {e}")

        if resp.status_code != 200:
            return access_pb2.CheckAccessResponse(accessGranted=False, message="No valid pass")

        pass_data = resp.json()

        # 2. gRPC к parking-service
        try:
            spot_id = reserve_spot(pass_data["passId"])
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.RESOURCE_EXHAUSTED:
                return access_pb2.CheckAccessResponse(accessGranted=False, message="No free spots")
            return access_pb2.CheckAccessResponse(accessGranted=False, message=f"Parking error: {e.code()}")

        # 3. Публикуем команду на открытие
        publish_gate_open(gate_id, plate, str(uuid.uuid4()), spot_id)
        return access_pb2.CheckAccessResponse(accessGranted=True, message="Gate opening")


def publish_gate_open(gate_id: str, plate: str, access_event_id: str, spot_id: str):
    conn = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
    ch = conn.channel()
    ch.queue_declare(queue="gate.open.command", durable=True)
    event = {
        "eventId": str(uuid.uuid4()),
        "eventType": "gate.open.command",
        "schemaVersion": 1,
        "occurredAt": datetime.now(timezone.utc).isoformat(),
        "payload": {
            "gateId": gate_id,
            "plate": plate,
            "reason": "VALID_PASS",
            "accessEventId": access_event_id,
            "spotId": spot_id,
        },
    }
    ch.basic_publish("", "gate.open.command", json.dumps(event),
                     properties=pika.BasicProperties(delivery_mode=2))
    conn.close()
    print(f"[access-service] published gate.open.command for {plate}")


# ---------- HTTP health ----------
app = FastAPI(title="access-service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"status": "ok"}


def run_grpc():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    access_pb2_grpc.add_AccessServiceServicer_to_server(AccessServicer(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    print("[access-service] gRPC on :50051")
    server.wait_for_termination()


if __name__ == "__main__":
    threading.Thread(target=run_grpc, daemon=True).start()
    uvicorn.run(app, host="0.0.0.0", port=8080)
