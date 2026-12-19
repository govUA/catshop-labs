variable "env_name" {
  type = string
}

variable "image_digest" {
  type = string
}

variable "edge_network" {
  type    = string
  default = "catshop-edge"
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "app_secret" {
  type      = string
  sensitive = true
}

variable "cat_greeting" {
  type = string
}

variable "log_level" {
  type    = string
  default = "info"
}

variable "cats_per_page" {
  type    = number
  default = 3
}

variable "app_count" {
  type    = number
  default = 2
}
