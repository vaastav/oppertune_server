import grpc
import json
import oppertune_pb2
import oppertune_pb2_grpc
import random

def make_instance(stub):
    req = oppertune_pb2.CreateInstanceRequest(
        instance_name="my_service",
        params=[
            oppertune_pb2.ParamDef(
                name="cache_size_mb",
                type="integer",
                initial_val="256",
                min=128,
                max=1024,
                step=64
            ),
            oppertune_pb2.ParamDef(
                name="enable_feature_x",
                type="categorical",
                initial_val="on",
                categories=["on", "off"]
            ),
            oppertune_pb2.ParamDef(
                name="timeout_ratio",
                type="real",
                initial_val="0.5",
                min=0.1,
                max=1.0,
                step=0.1
            )
        ]
    )
    resp = stub.CreateInstance(req)
    print("CreateInstance:", resp)

def get_config_and_report(stub):
    inst = "my_service"
    p = stub.Predict(oppertune_pb2.PredictRequest(instance_name=inst))
    config = json.loads(p.config_json)
    print("Config from server:", config)
    request_id = p.request_id

    # Here you would apply the config, run your workload, measure metrics → compute reward
    reward = random.random()
    r = stub.ReportReward(oppertune_pb2.RewardRequest(
        instance_name=inst,
        request_id=request_id,
        reward=reward
    ))
    print("ReportReward:", r)
    

def main():
    channel = grpc.insecure_channel("localhost:5005")
    stub = oppertune_pb2_grpc.OppertuneServiceStub(channel)

    make_instance(stub)

    # Example loop
    for _ in range(50):
        get_config_and_report(stub)

if __name__ == '__main__':
    main()