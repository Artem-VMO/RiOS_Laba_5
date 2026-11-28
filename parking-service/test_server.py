import os
import grpc
import pytest
from concurrent import futures
import parking_pb2
import parking_pb2_grpc
from server import ParkingServicer

@pytest.fixture
def grpc_server():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=1))
    parking_pb2_grpc.add_ParkingServiceServicer_to_server(ParkingServicer(), server)
    port = server.add_insecure_port("[::]:50053")
    server.start()
    yield port
    server.stop(0)

def test_reserve_spot_ok(grpc_server):
    os.environ["PARKING_MODE"] = "ok"
    with grpc.insecure_channel(f"localhost:{grpc_server}") as channel:
        stub = parking_pb2_grpc.ParkingServiceStub(channel)
        resp = stub.ReserveSpot(parking_pb2.ReserveSpotRequest(passId="test"))
        assert resp.ttlSeconds == 30

def test_reserve_spot_fail(grpc_server):
    os.environ["PARKING_MODE"] = "fail"
    with grpc.insecure_channel(f"localhost:{grpc_server}") as channel:
        stub = parking_pb2_grpc.ParkingServiceStub(channel)
        with pytest.raises(grpc.RpcError) as exc:
            stub.ReserveSpot(parking_pb2.ReserveSpotRequest(passId="test"))
        assert exc.value.code() == grpc.StatusCode.RESOURCE_EXHAUSTED
