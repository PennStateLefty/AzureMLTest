from azure.ai.ml import command, MLClient
from azure.ai.ml.entities import JobResourceConfiguration, Environment
from azure.identity import DefaultAzureCredential
import dotenv
import os

# Load environment variables from .env file
dotenv.load_dotenv()

ml_client = MLClient(
    DefaultAzureCredential(),
    subscription_id=os.getenv("SUBSCRIPTION_ID"),
    resource_group_name=os.getenv("RESOURCE_GROUP"),
    workspace_name=os.getenv("WORKSPACE_NAME"),
)

# Define the environment the AzureML job will use
job_environment = Environment(
    name="aks-gpu-environment",
    description="Environment with GPU support",
    image="mcr.microsoft.com/azureml/openmpi4.1.0-cuda11.8-cudnn8-ubuntu22.04:latest",
)

ml_client.environments.create_or_update(job_environment)

# Define job-specific resource requirements
resource_config = JobResourceConfiguration(
    instance_type="nvidiagpuinstancetype",
    properties={
        "requests": {"cpu": "2", "memory": "8Gi"},
        "limits": {"cpu": "4", "memory": "16Gi", "nvidia.com/gpu": "1"},
    }
)

job = command(
    code=".",
    command="python -c 'print(\"hello from AKS\")' && nvidia-smi || true",
    compute="k8s-compute",
    environment=job_environment,
    resources=resource_config,
    experiment_name="fail-with-oversubscribe-resources-test",
)

ml_client.jobs.create_or_update(job)