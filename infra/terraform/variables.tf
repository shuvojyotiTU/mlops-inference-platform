variable "subscription_id" {
  type        = string
  description = "Azure subscription ID"
}

variable "location" {
  type        = string
  default     = "germanywestcentral"
  description = "Azure region"
}

variable "environment" {
  type        = string
  default     = "dev"
  description = "Environment name used in resource names"
}

variable "kubernetes_version" {
  type        = string
  default     = null
  description = "AKS version; null uses the region default"
}

variable "system_node_size" {
  type    = string
  default = "Standard_D2s_v5"
}

variable "inference_node_size" {
  type    = string
  default = "Standard_D4s_v5"
}

variable "inference_node_min" {
  type    = number
  default = 1
}

variable "inference_node_max" {
  type    = number
  default = 5
}

variable "admin_group_object_ids" {
  type        = list(string)
  default     = []
  description = "Entra ID groups with cluster-admin rights"
}

variable "tags" {
  type    = map(string)
  default = {}
}
