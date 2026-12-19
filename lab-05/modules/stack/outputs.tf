output "network_name" {
  value = docker_network.env.name
}

output "proxy_name" {
  value = docker_container.proxy.name
}
