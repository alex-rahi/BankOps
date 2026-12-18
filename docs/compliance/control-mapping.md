# Control mapping

This mapping shows how the demo relates to common financial-services control families. It is not an assessment, attestation, or certification against NIST, FFIEC, or PCI DSS.

| Practice | Where it shows up |
| --- | --- |
| Least privilege | Customer, support, and auditor roles. No seeded admin. Support cannot transfer. |
| Identification and authentication | Password plus simulated MFA, device list, session revocation. |
| Access reviews | Staff accounts are separate from customers. Dashboard approvals are local records, not production access. |
| Audit | Audit service records login and transfer results. Auditor role is required to read them. |
| Change management | Merge request template, protected main, manual production job. |
| Separation of duties | App deploy and Terraform apply are different jobs. Author is not the production approver in the documented process. |
| Encryption in transit | Compose and the intended AWS design use private data paths. Local HTTP is for the laptop only. |
| Encryption at rest | RDS storage encryption and S3 default encryption are in Terraform, created only when infrastructure is enabled. |
| Flaw remediation | Security jobs and the exception workflow in `docs/security.md`. |
| Boundary protection | Security groups, WAF on the ALB, Kubernetes default-deny network policy. |
| Contingency planning | Backup retention on RDS, the local recovery exercise, `docs/disaster-recovery.md`. |
| Identification of software | CycloneDX job output when Trivy runs in CI. |
| Configuration management | Terraform plan artifacts, Helm values per environment, `DEMO_MODE` refused outside local and test. |

PCI DSS ideas apply only in the narrow sense that full card or account numbers are not stored. The demo does not take cards and does not claim a PCI scope.

SSDF-style practices in the pipeline are pinning dependencies, scanning for secrets, keeping production publish behind a manual gate, and keeping a record of what was tested.
