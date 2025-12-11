import grpc
from concurrent import futures
import json

import oppertune_pb2
import oppertune_pb2_grpc

from oppertune.algorithms.hybrid_solver import HybridSolver
from oppertune.core.values import Categorical, Integer, Real

_tuning_instances = {}
_best_configs = {}
_all_configs = {}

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
        _best_configs[request.instance_name] = None
        _all_configs[request.instance_name] = {}

        return oppertune_pb2.CreateInstanceResponse(instance_name=request.instance_name, success=True, message="Instance created")

    def Predict(self, request, context):
        inst = _tuning_instances.get(request.instance_name)
        if not inst:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Instance not found")
            return oppertune_pb2.PredictResponse()

        config, req_id = inst.predict()
        json_conf = json.dumps(config)
        inst_confs = _all_configs[request.instance_name]
        inst_confs[req_id] = json_conf
        return oppertune_pb2.PredictResponse(instance_name=request.instance_name, request_id=req_id, config_json=json_conf)

    def ReportReward(self, request, context):
        inst = _tuning_instances.get(request.instance_name)
        if not inst:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Instance not found")
            print("Instance not found")
            return oppertune_pb2.RewardResponse(ok=False, message="Instance not found")
        try:
            inst.store_reward(request.request_id, request.reward)
            inst.set_reward(request.reward)
            best_conf = _best_configs.get(request.instance_name)
            if best_conf is None:
                _best_configs[request.instance_name] = (request.request_id, request.reward)
            else:
                rid, score = best_conf
                if request.reward > score:
                    _best_configs[request.instance_name] = (request.request_id, request.reward)
            return oppertune_pb2.RewardResponse(ok=True, message="Reward recorded")
        except Exception as e:
            print("Report Reward exception:", str(e))
            return oppertune_pb2.RewardResponse(ok=False, message=str(e))

    def GetBestConfiguration(self, request, context):
        inst = _tuning_instances.get(request.instance_name)
        if not inst:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("Instance not found")
            return oppertune_pb2.BestConfigurationResponse(has_result=False, score=-1.0, config_json="")
        best = _best_configs[request.instance_name]
        if best is None:
            context.set_code(grpc.StatusCode.NOT_FOUND)
            context.set_details("No configuration found")
            return oppertune_pb2.BestConfigurationResponse(has_result=False, score=-1.0, config_json="")
        try:
            rid, score = best
            confs = _all_configs[request.instance_name]
            best_conf = confs[rid]
            return oppertune_pb2.BestConfigurationResponse(has_result=True, score=score, config_json=best_conf)
        except Exception as e:
            return oppertune_pb2.BestConfigurationResponse(has_result=False, score=-1.0, config_json="")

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
