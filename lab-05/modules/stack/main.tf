terraform {
  required_version = ">= 1.6"

  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0.2"
    }
  }
}

resource "docker_network" "env" {
  name = "catshop-${var.env_name}"
}

resource "docker_volume" "pgdata" {
  name = "catshop-${var.env_name}-pgdata"
}

resource "docker_image" "postgres" {
  name         = "postgres:16-alpine"
  keep_locally = true
}

resource "docker_image" "nginx" {
  name         = "nginx:1.27-alpine"
  keep_locally = true
}

resource "docker_image" "app" {
  name         = var.image_digest
  keep_locally = true
}

resource "docker_container" "db" {
  name    = "catshop-${var.env_name}-db"
  image   = docker_image.postgres.image_id
  restart = "unless-stopped"

  env = [
    "POSTGRES_DB=catshop",
    "POSTGRES_USER=catshop",
    "POSTGRES_PASSWORD=${var.db_password}",
  ]

  networks_advanced {
    name = docker_network.env.name
  }

  volumes {
    volume_name    = docker_volume.pgdata.name
    container_path = "/var/lib/postgresql/data"
  }
}

resource "docker_container" "app" {
  count   = var.app_count
  name    = "catshop-${var.env_name}-app-${count.index}"
  image   = docker_image.app.image_id
  restart = "unless-stopped"

  env = [
    "APP_ENV=${var.env_name}",
    "LOG_LEVEL=${var.log_level}",
    "CAT_GREETING=${var.cat_greeting}",
    "CATS_PER_PAGE=${var.cats_per_page}",
    "APP_SECRET=${var.app_secret}",
    "DATABASE_URL=postgresql://catshop:${var.db_password}@catshop-${var.env_name}-db:5432/catshop",
    "IMAGE_DIGEST=${var.image_digest}",
  ]

  networks_advanced {
    name = docker_network.env.name
  }
}

resource "docker_container" "proxy" {
  name    = "catshop-${var.env_name}-proxy"
  image   = docker_image.nginx.image_id
  restart = "unless-stopped"

  networks_advanced {
    name = docker_network.env.name
  }

  networks_advanced {
    name = var.edge_network
  }

  upload {
    file = "/etc/nginx/conf.d/default.conf"
    content = templatefile("${path.module}/nginx.conf.tftpl", {
      upstreams = [for a in docker_container.app : a.name]
    })
  }
}
