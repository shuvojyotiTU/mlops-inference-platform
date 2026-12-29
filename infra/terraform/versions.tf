terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.10"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }

  # Remote state in Azure Storage. Supply values at init time, e.g.:
  #   terraform init -backend-config="resource_group_name=tfstate-rg" \
  #     -backend-config="storage_account_name=<name>" -backend-config="container_name=tfstate" \
  #     -backend-config="key=mlops-inference-platform.tfstate"
  backend "azurerm" {}
}

provider "azurerm" {
  subscription_id = var.subscription_id
  features {}
}
