import grpc
from concurrent import futures
import json

import oppertune_pb2
import oppertune_pb2_grpc

from oppertune.algorithms.hybrid_solver import HybridSolver
from oppertune.core.values import Categorical, Integer, Real

_tuning_instances = {}

class OppertuneService(oppertune_pb2_grpc.OppertuneServiceServicer):
    
    def CreateInstance(self, request, context):
        params = []
        for p in request.params:
            if p.type == "categorical":
                params.append(Categorical(name=p.name, val=p.initial_val, categories=tuple(p.categories)))
            elif p.type == "integer":
                params.append(Integer(name=p.name, val=int(float(p.initial_val)), min=int(p.min), max=int(p.max), step=int(p.step) if p.step > 0 else 1))
            elif p.type == "real":
                params.append(Real(name=p.name, val=float(p.initial_val), min=float(p.min), max=float(p.max), step=float(p.step) if p.step > 0 else None))
            else:
                return oppertune_pb2.CreateInstanceResponse(instance_name=request.instance_name, success=False, message=f"Unknown parameter type: {p.type}")
        solver = HybridSolver(parameters=params, categorical_algorithm="exponential_weights_slates", numerical_algorithm="bluefin")
        _tuning_instances[request.instance_name] = solver

        return oppertune_pb2.CreateInstanceResponse(instance_name=request.instance_name, success=True, message="Instance created")

    def Predict(self, request, context):
        inst = _tuning_instances.get(request.instance_name)
        if not inst:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Instance not found")
            return oppertune_pb2.PredictResponse()

        config, req_id = inst.predict()
        return oppertune_pb2.PredictResponse(instance_name=request.instance_name, request_id=req_id, config_json=json.dumps(config))

    def ReportReward(self, request, context):
        inst = _tuning_instances.get(request.instance_name)
        if not inst:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Instance not found")
            return oppertune_pb2.RewardResponse(ok=False, message="Instance not found")
        try:
            inst.store_reward(request.request_id, request.reward)
            inst.set_reward(request.reward)
            return oppertune_pb2.RewardResponse(ok=True, message="Reward recorded")
        except Exception as e:
            return oppertune_pb2.RewardResponse(ok=False, message=str(e))

def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    oppertune_pb2_grpc.add_OppertuneServiceServicer_to_server(
        OppertuneService(), server
    )
    server.add_insecure_port("[::]:5005")
    server.start()
    print("OPPerTune gRPC service running on port 5005")
    server.wait_for_termination()

if __name__ == '__main__':
    serve()