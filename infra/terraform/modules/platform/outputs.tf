output "created" {
  value = var.create_infrastructure
}

output "vpc_id" {
  value = try(aws_vpc.this[0].id, null)
}

output "cluster_name" {
  value = try(aws_eks_cluster.this[0].name, null)
}
