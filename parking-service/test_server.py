import os
import grpc
import pytest
from concurrent import futures
import parking_pb2
import parking_pb2_grpc
import server  # <--- Важно: импортируем модуль целиком

@pytest.fixture
def grpc_server():
    server_instance = grpc.server(futures.ThreadPoolExecutor(max_workers=1))
    parking_pb2_grpc.add_ParkingServiceServicer_to_server(server.ParkingServicer(), server_instance)
    port = server_instance.add_insecure_port("[::]:50053")
    server_instance.start()
    yield port
    server_instance.stop(0)

def test_reserve_spot_ok(grpc_server):
    server.PARKING_MODE = "ok" # <--- Меняем переменную модуля напрямую
    with grpc.insecure_channel(f"localhost:{grpc_server}") as channel:
        stub = parking_pb2_grpc.ParkingServiceStub(channel)
        resp = stub.ReserveSpot(parking_pb2.ReserveSpotRequest(passId="test"))
        assert resp.ttlSeconds == 30

def test_reserve_spot_fail(grpc_server):
    server.PARKING_MODE = "fail" # <--- Меняем переменную модуля напрямую
    with grpc.insecure_channel(f"localhost:{grpc_server}") as channel:
        stub = parking_pb2_grpc.ParkingServiceStub(channel)
        with pytest.raises(grpc.RpcError) as exc:
            stub.ReserveSpot(parking_pb2.ReserveSpotRequest(passId="test"))
        assert exc.value.code() == grpc.StatusCode.RESOURCE_EXHAUSTED
