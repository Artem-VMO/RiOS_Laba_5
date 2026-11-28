import json
import os
import threading
import time

import pika
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI(title="pass-service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

RABBIT_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")

# In-memory «база». ACTIVE — пропуск валиден, PENDING — ждёт оплаты.
PASSES = {
    "А001АА161": {"id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "status": "ACTIVE"},
    "В777ВВ777": {"id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb", "status": "PENDING"},
}


def consume_payment_completed():
    while True:
        try:
            conn = pika.BlockingConnection(pika.ConnectionParameters(RABBIT_HOST))
            ch = conn.channel()
            ch.queue_declare(queue="payment.completed", durable=True)

            def callback(ch, method, properties, body):
                event = json.loads(body)
                payload = event.get("payload", {})
                pass_id = payload.get("passId")
                for plate, info in PASSES.items():
                    if info["id"] == pass_id:
                        info["status"] = "ACTIVE"
                        print(f"[pass-service] activated pass {pass_id} for {plate}")
                ch.basic_ack(delivery_tag=method.delivery_tag)

            ch.basic_consume(queue="payment.completed", on_message_callback=callback)
            print("[pass-service] waiting for payment.completed")
            ch.start_consuming()
        except Exception as e:
            print(f"[pass-service] rabbit error: {e}, retry in 5s")
            time.sleep(5)


threading.Thread(target=consume_payment_completed, daemon=True).start()


@app.get("/internal/v1/passes/check")
def check_pass(plate: str = Query(...)):
    info = PASSES.get(plate)
    if not info or info["status"] != "ACTIVE":
        return JSONResponse(status_code=404, content={
            "type": "https://example.com/problems/pass-not-found",
            "title": "Pass not found or inactive",
            "status": 404,
            "detail": f"No active pass for plate {plate}",
        })
    return {"isValid": True, "passId": info["id"]}
