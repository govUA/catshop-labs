output "url" {
  description = "Entrypoint URL for the proxy"
  value       = "http://${var.bind_ip}:${var.port}"
}
