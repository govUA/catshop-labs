variable "docker_host" {
  type = string
}

variable "port" {
  type = number
}

variable "bind_ip" {
  type    = string
  default = "127.0.0.1"
}

variable "public_url" {
  type    = string
  default = ""
}
