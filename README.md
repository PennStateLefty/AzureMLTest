# Azure Machine Learning with AKS NVIDIA Nodes Testing

## Contents
- [Azure Machine Learning Compute & Resource Abstractions](#azure-machine-learning-compute--resource-abstractions)
- [Project Assets & Usage](#project-assets--usage)


## Azure Machine Learning Compute & Resource Abstractions

This document summarizes key concepts and mental models explored while learning how Azure Machine Learning (Azure ML) schedules and executes workloads across different compute targets—particularly Kubernetes (AKS).

### 🧭 Overview

Azure Machine Learning introduces a hierarchy of compute abstractions that separate where a job runs (compute target) from how resources are allocated (instance type and job resources). Understanding this hierarchy helps reconcile developer expectations (e.g., requests and limits) with Azure ML’s orchestration model.

### ⚙️ Core Abstractions

| Layer | Purpose | Analogy |
|-------|---------|---------|
| Compute | Defines where jobs can execute (AmlCompute, AKS, Compute Instance, etc.) | "Cluster" or "Fleet" |
| Instance Type | Defines what kind of node and resources are available (CPU/GPU class, limits, tolerations, selectors) | "Runner label" or "hardware class" |
| Job Resources | Defines how much of those resources a specific job requests or limits itself to | "Container-level resources" or "build spec" |

The three work together as:

Compute (cluster) → InstanceType (node policy) → Job.resources (job intent)

### 🧩 Key Mental Models

1. Compute vs. Instance Type
  - Compute = the fleet identity.
    - Example: “Run this on our AKS cluster or managed AmlCompute pool.”
  - Instance Type = the hardware profile within that fleet.
    - Example: “Use the GPU node pool with 1×L4 and 32 GiB RAM.”

For AKS, Instance Types are implemented as CRDs (InstanceType) that specify node selectors, requests, limits, and tolerations.

### 2. Training vs. Inference Behavior

| Context | What Determines Pod Resources | Notes |
|---------|-------------------------------|-------|
| Training / Batch Jobs on AKS | The Instance Type CRD | Job-level requests/limits in code are ignored. The Instance Type fully defines the pod spec. |
| Inference Deployments (Online/Batch) | The deployment's resources block, validated against the Instance Type | AML enforces that the job's requests ≤ Instance Type limits before deploying. |
| Managed AmlCompute | The VM SKU of the cluster | instance_type not used; all nodes share the same shape. |

### 3. Resource Resolution Flow
  1. User selects compute (target cluster).
  2. User specifies instance_type (Instance Type CRD name).
  3. Azure ML merges any provided resources overrides (if applicable).
  4. Azure ML validates compatibility with the compute and Instance Type definitions.
  5. Job is dispatched with the effective node selector, requests, and limits.

Think of Instance Type as the default + policy boundary,
and resources as the experiment-level intent inside that boundary.

### 4. Analogy to Distributed Systems

| Azure ML Concept | Distributed Systems Equivalent |
|---|---|
| Compute Target | Cluster / Fleet |
| Instance Type | Node Pool or Runner Label |
| Job | Pipeline step or Batch Task |
| Job Resources | Container Spec |
| Model Registry | Artifact Repository |
| Endpoint Deployment | Release Deployment |


### 5. Governance vs. Flexibility

| Goal | Who Defines | Example |
|------|-------------|---------|
| Governance / Consistency | Platform Admins | Standardized Instance Types for cost, quota, and compliance. |
| Flexibility / Experimentation | Data Scientists & Devs | Optional resources overrides (valid only for inference) to fine-tune workloads. |

Admins can lean the platform toward governance by limiting who can create or modify Instance Types, ensuring that developers simply pick from approved profiles.

### 🧠 Summary of Working Model
1.	Compute = “Where it runs.”
2.	Instance Type = “Default hardware profile + policy.”
3.	Resources = “Optional per-job overrides (mostly for inference).”

For **training jobs** on AKS, the Instance Type’s spec is authoritative; any requests/limits in code are ignored.

For **inference deployments**, overrides are validated and applied if within the Instance Type envelope.

## 🔍 Practical Implications
- Consistency: Define a small catalog of Instance Types to abstract the heterogeneous clusters behind them.
- Simplicity for data scientists: They only need to specify instance_type="gpu-small" without worrying about AKS node pools.
- Predictability for ops: Instance Types serve as quotas, ensuring workloads stay within schedulable and cost-controlled bounds.
- Flexibility where it matters: Inference deployments can still tune container-level requests/limits while staying inside those bounds.

### 🧾 Takeaway Mental Model

Azure ML = an orchestrator of compute contracts.
- Compute provides the execution boundary.
- Instance Type defines contractual resource classes.
- Job Resources express runtime intent, validated by the contract.

The platform merges all three to ensure every workload is both portable (abstracted from raw infra) and governed (enforced by policy).

### 🧭 Appendix: Resource Resolution Flow

```mermaid
flowchart TD

subgraph Dev["🧑‍💻 Developer / Data Scientist"]
  A1["Define job or deployment"]
  A2["Specify compute + instance_type + (resources)"]
  A1 --> A2
end

subgraph AML["☁️ Azure ML Control Plane"]
  B1["Resolve compute target"]
  B2["Retrieve InstanceType / VM profile"]
  B3["Validate resource compatibility"]
  B4["Build workload manifest"]
  AMLPolicy["Admin policies / Quotas / RBAC"]
  AMLPolicy -. influences .-> B3
end

subgraph Runtime["⚙️ Compute Runtime"]
  C1["Operator receives manifest"]
  C2["Scheduler applies nodeSelector & tolerations"]
  C3["Pod(s) launched with effective requests/limits"]
  C4["Workload executes (train / score / serve)"]
  C1 --> C2 --> C3 --> C4
end

Dev --> AML --> Runtime

%% Annotations (must use this syntax for flowcharts)
AML:::annotated
Runtime:::annotated

classDef annotated fill:#fff,stroke:#000,stroke-width:1px;

%% Use callouts instead of note blocks
%% Mermaid flowcharts don't support 'note right of' syntax natively
%% So we simulate with extra nodes and dotted links
Note1["Validation timing varies by workload type"]
Note2["Enforcement occurs at K8s / VM level"]

Note1 -.-> AML
Note2 -.-> Runtime

style Dev fill:#DDF,stroke:#336
style AML fill:#E8FFE8,stroke:#363
style Runtime fill:#FFF3DD,stroke:#663
style Note1 fill:#FFFFEE,stroke:#999,stroke-dasharray: 3 3
style Note2 fill:#FFFFEE,stroke:#999,stroke-dasharray: 3 3
```

## Project Assets & Usage

This repository contains example configurations and scripts for deploying and testing Azure ML workloads on Kubernetes.

### Directory Structure

- **`src/`** - Python source code for training jobs
  - `main.py` - Main training script
  - `requirements.txt` - Python dependencies
- **`helm/`** - Helm chart configurations
  - `gpu-operator/nvidia-gpu-operator-values.yaml` - NVIDIA GPU operator configuration values
- **Root-level YAML files**:
  - `gpu-instancetype.yaml` - Instance Type CRD definition for GPU nodes
  - `job.yml` - Azure ML job definition
  - `nvidia-test-container.yaml` - Test deployment for NVIDIA GPU validation
  - `standard-k8s-deployment.yml` - Standard Kubernetes deployment example
- **Scripts**:
  - `kickoff-job.sh` - Shell script to submit Azure ML jobs

### Using the Kubernetes Configurations

- **Deploy the NVIDIA GPU Operator** (if using GPU nodes):
  ```bash
  helm install gpu-operator -f helm/gpu-operator/nvidia-gpu-operator-values.yaml nvidia/gpu-operator
  ```

- **Add the Azure ML extension to your Kubernetes cluster**:
  - Follow the guidance found [here](https://learn.microsoft.com/en-us/azure/machine-learning/how-to-deploy-kubernetes-extension?view=azureml-api-2&tabs=deploy-extension-with-cli)

- **Apply the GPU Instance Type CRD**:
  ```bash
  kubectl apply -f gpu-instancetype.yaml
  ```

- **Test GPU availability**:
  ```bash
  kubectl apply -f nvidia-test-container.yaml
  ```

### Setting Up Your Python Environment

1. **Create a virtual environment**:
   ```bash
   python3 -m venv .venv
   ```

2. **Activate the virtual environment**:
   ```bash
   # On macOS/Linux:
   source .venv/bin/activate
   
   # On Windows:
   .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r src/requirements.txt
   ```

4. **Configure environment variables**:
   - Copy the sample environment file:
     ```bash
     cp .env.sample .env
     ```
   - Edit `.env` with your Azure credentials and configuration (see `.env.sample` for required variables)

### Quick Start

1. Ensure you have configured your `.env` file with Azure credentials
2. Activate your Python virtual environment
3. Review and customize the job configuration in `job.yml`
4. Submit a job using the kickoff script:
   ```bash
   ./kickoff-job.sh
   ```

   This demonstrates how to initiate a job via the Azure CLI with the Azure ML extension installed
5. Navigate to the `src` folder in your terminal
6. Run `python main.py`
   
   This demonstrates how to initiate a job via the AzureML Python SDK