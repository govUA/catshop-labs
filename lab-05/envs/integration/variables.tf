variable "docker_host" {
  type = string
}

variable "image_digest" {
  type = string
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
  default = "debug"
}

variable "cats_per_page" {
  type    = number
  default = 2
}
