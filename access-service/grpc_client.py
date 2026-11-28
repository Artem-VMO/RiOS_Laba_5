import grpc

import parking_pb2
import parking_pb2_grpc

PARKING_ADDR = "parking-service:50051"


def reserve_spot(pass_id: str) -> str:
    with grpc.insecure_channel(PARKING_ADDR) as channel:
        stub = parking_pb2_grpc.ParkingServiceStub(channel)
        resp = stub.ReserveSpot(parking_pb2.ReserveSpotRequest(passId=pass_id))
        return resp.spotId
