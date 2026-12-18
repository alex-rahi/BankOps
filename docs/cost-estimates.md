# Cost notes

No AWS account was billed from this project. `create_infrastructure` is false, so the default plan creates nothing.

If someone later enables it, the expensive parts are usually:

- one EKS control plane per environment
- one NAT gateway, plus data processing
- the load balancer
- RDS and ElastiCache, even at the smallest sizes
- the nodes, which dominate if the instance size grows

Public list prices change. The EKS control plane has long been on the order of $70 a month per cluster, and a NAT gateway has an hourly charge plus data. Those are reminders of the shape of the bill, not a quote. Use the AWS pricing calculator for the region and sizes in `infra/terraform/modules/platform` before any apply.

Running three full environments multiplies the control plane, NAT, and database charges. A portfolio demo should keep `create_infrastructure` false and use the local process stack.

GitLab shared runners and macOS runners are a separate cost. A Mac for iOS builds is often the largest delivery cost if it is a dedicated machine.

Grafana and Prometheus in Docker Compose are local and do not add an AWS charge.
