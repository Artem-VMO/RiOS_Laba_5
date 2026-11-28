import os
import threading
from concurrent import futures

import grpc
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import parking_pb2
import parking_pb2_grpc

PARKING_MODE = os.getenv("PARKING_MODE", "ok")  # ok | fail


class ParkingServicer(parking_pb2_grpc.ParkingServiceServicer):
    def ReserveSpot(self, request, context):
        print(f"[parking-service] ReserveSpot passId={request.passId} mode={PARKING_MODE}")
        if PARKING_MODE == "fail":
            context.abort(grpc.StatusCode.RESOURCE_EXHAUSTED, "No free spots")
        return parking_pb2.ReserveSpotResponse(
            spotId="11111111-1111-1111-1111-111111111111",
            ttlSeconds=30,
        )


def run_grpc():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    parking_pb2_grpc.add_ParkingServiceServicer_to_server(ParkingServicer(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    print(f"[parking-service] gRPC on :50051, mode={PARKING_MODE}")
    server.wait_for_termination()


# ---------- HTTP admin ----------
app = FastAPI(title="parking-service admin")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class ModeBody(BaseModel):
    mode: str  # "ok" | "fail"


@app.get("/admin/mode")
def get_mode():
    return {"mode": PARKING_MODE}


@app.post("/admin/mode")
def set_mode(body: ModeBody):
    global PARKING_MODE
    if body.mode not in ("ok", "fail"):
        return {"error": "mode must be 'ok' or 'fail'"}, 400
    PARKING_MODE = body.mode
    print(f"[parking-service] mode switched to {PARKING_MODE}")
    return {"mode": PARKING_MODE}


def run_http():
    uvicorn.run(app, host="0.0.0.0", port=8080, log_level="warning")


if __name__ == "__main__":
    threading.Thread(target=run_grpc, daemon=True).start()
    run_http()
