# Infrastructure

Terraform lives in `infra/terraform`. Every environment module defaults `create_infrastructure` to false, which creates no AWS resources. Do not set it to true unless you intend to pay for the resources and have reviewed a plan.

When enabled, the platform module builds a two-AZ VPC, public and private subnets, an internet gateway, one NAT gateway, route tables, security groups, EKS with a managed node group, ECR repositories, encrypted RDS PostgreSQL, encrypted ElastiCache Redis, an ALB, a regional WAF web ACL, Secrets Manager, an encrypted audit bucket, CloudTrail, CloudWatch log retention, AWS Config, and a monthly budget. Route 53 and ACM are created only when a domain name is provided. GitLab OIDC is created only when a thumbprint is supplied at apply time. Do not commit a thumbprint.

Remote state is documented in `infra/terraform/backend.tf.example`. It is not active, so `terraform init -backend=false` works without an AWS account. State locking would use a DynamoDB table once the backend is copied into place.

The infrastructure child pipeline validates formatting and configuration. Apply jobs are manual and exit without applying.

Helm chart: `infra/helm/securebank`. It renders a deployment, service, HPA, and PDB per service, plus a default-deny network policy. Pods run as non-root with a read-only root filesystem and a writable `/tmp`. Ingress and external-secrets are off in the default values.

Local Kubernetes is optional. `infra/k8s/kind-config.yaml` is a two-worker kind cluster. It was not started in this workspace.

```bash
kind create cluster --config infra/k8s/kind-config.yaml
helm template securebank infra/helm/securebank
```

Postgres and Redis are outside the chart. Point the workloads at those endpoints with secrets, not with values committed to git.
