variable "docker_host" {
  description = "Docker daemon socket or SSH endpoint"
  type        = string
}

variable "port" {
  description = "Host port exposed by the proxy"
  type        = number
}

variable "bind_ip" {
  description = "Host IP address for the proxy port"
  type        = string
  default     = "127.0.0.1"
}

variable "web_count" {
  description = "Number of web backend copies"
  type        = number
  default     = 2
}
