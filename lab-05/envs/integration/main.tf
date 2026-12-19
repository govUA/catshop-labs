terraform {
  required_version = ">= 1.6"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0.2"
    }
  }
}

provider "docker" {
  host = var.docker_host
}

module "stack" {
  source = "../../modules/stack"

  env_name      = "integration"
  image_digest  = var.image_digest
  db_password   = var.db_password
  app_secret    = var.app_secret
  cat_greeting  = var.cat_greeting
  log_level     = var.log_level
  cats_per_page = var.cats_per_page
}
