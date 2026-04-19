# Multi-Tier K8s Orchestration

A production-style Kubernetes setup for a 3-tier web application — **Auth, API, and Frontend** — backed by **MySQL**, secured with **RBAC + NetworkPolicies**, and exposed via **Gateway API with automated SSL/TLS** using cert-manager.

---

## Architecture

```
Internet
   │
   ▼
[Gateway API]  ←── cert-manager (Let's Encrypt TLS)
   │
   ├──── /auth/*  ──► [Auth Service]  ──► [MySQL]
   │                       ↑
   ├──── /api/*   ──► [API Service] ──┘
   │
   └──── /*       ──► [Frontend]
```

| Tier       | Component      | Port | Description                        |
|------------|---------------|------|------------------------------------|
| Data       | MySQL         | 3306 | Persistent database (StatefulSet)  |
| Auth       | auth-service  | 8001 | JWT login / logout / token verify  |
| Backend    | api-service   | 8002 | Business logic, calls Auth + MySQL |
| Frontend   | frontend      | 3000 | React/Next.js served via Nginx     |
| Gateway    | Gateway API   | 443  | TLS termination + routing          |

---

## Project Structure

```
k8s-project/
├── manifests/
│   ├── mysql/        # StatefulSet, PVC, Service, Secret
│   ├── auth/         # Deployment, Service, ConfigMap, HPA
│   ├── api/          # Deployment, Service, ConfigMap, HPA
│   ├── frontend/     # Deployment, Service, ConfigMap
│   ├── gateway/      # GatewayClass, Gateway, HTTPRoute, ClusterIssuer, Certificate
│   └── rbac/         # ServiceAccounts, Roles, RoleBindings, NetworkPolicies
└── scripts/
    └── deploy.py     # Python orchestrator (deploy / teardown / status)
```

---

## Prerequisites

- Kubernetes cluster (minikube / kind / EKS / GKE)
- `kubectl` configured
- [cert-manager](https://cert-manager.io/docs/installation/) installed
- [Gateway API CRDs](https://gateway-api.sigs.k8s.io/guides/) installed
- Python 3.10+

---

## Quick Start

### 1. Clone the repo
```bash
git clone https://github.com/yourusername/k8s-multi-tier-webapp.git
cd k8s-multi-tier-webapp
```

### 2. Update your domain
Edit `manifests/gateway/gateway.yaml` and replace `yourdomain.com` with your real domain.
Update `your-email@yourdomain.com` in the ClusterIssuer.

### 3. Update image names
Replace `your-registry/auth-service:latest` etc. in each manifest with your real container images.

### 4. Deploy everything
```bash
python3 scripts/deploy.py --action deploy
```

### 5. Check status
```bash
python3 scripts/deploy.py --action status
```

### 6. Tear down
```bash
python3 scripts/deploy.py --action teardown
```

---

## Security Hardening

| Feature | Detail |
|---|---|
| RBAC | Each service has its own ServiceAccount with least-privilege Role |
| NetworkPolicy | MySQL only reachable by auth-service and api-service |
| Secrets | Credentials stored in K8s Secrets, never in ConfigMaps |
| Pod Security | `runAsNonRoot`, `readOnlyRootFilesystem`, `allowPrivilegeEscalation: false` |
| TLS | Automated via cert-manager + Let's Encrypt |
| Token Mount | `automountServiceAccountToken: false` on all ServiceAccounts |

---

## Scaling

Each tier has a HorizontalPodAutoscaler (HPA):

| Service      | Min Replicas | Max Replicas | CPU Trigger |
|-------------|-------------|-------------|-------------|
| auth-service | 2           | 6           | 70%         |
| api-service  | 2           | 8           | 70%         |
| frontend     | 2           | 6           | 70%         |

---

## Resume Bullet Points

> *"Deployed 3-tier Kubernetes architecture (Auth, API, Frontend) with MySQL on StatefulSet, automated SSL/TLS via cert-manager + Gateway API, and hardened cluster using RBAC, NetworkPolicies, and pod security contexts."*

---

## Tech Stack

`Kubernetes` `MySQL 8.0` `Gateway API` `cert-manager` `Let's Encrypt` `RBAC` `Python 3` `Nginx` `Docker`
