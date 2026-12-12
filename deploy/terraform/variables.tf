variable "name" {
  type        = string
  default     = "intendant-demo"
  description = "Identifiant de l'installation et valeur du tag de coûts IntendantDemo."
  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{2,30}$", var.name))
    error_message = "Choisir un nom ASCII en minuscules de 3 à 31 caractères."
  }
}

variable "ami_id" {
  type        = string
  description = "AMI Amazon Linux 2023 x86_64 épinglée à Paris, avec AWS CLI et agent SSM."
  validation {
    condition     = can(regex("^ami-[a-f0-9]{17}$", var.ami_id))
    error_message = "Indiquer un identifiant AMI EC2 long."
  }
}

variable "zone_id" {
  type        = string
  description = "Zone Route 53 publique préexistante, dont le domaine de démo est un sous-domaine."
}

variable "domain" {
  type        = string
  description = "Nom DNS dédié à Intendant, sans point final."
  validation {
    condition     = can(regex("^([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}$", var.domain))
    error_message = "Indiquer un nom DNS public, sans schéma ni point final."
  }
}

variable "secret_arn" {
  type        = string
  description = "ARN complet du secret JSON préexistant à Paris."
  validation {
    condition     = can(regex("^arn:aws:secretsmanager:eu-west-3:[0-9]{12}:secret:[a-zA-Z0-9/_+=.@-]+-[a-zA-Z0-9]{6}$", var.secret_arn))
    error_message = "Indiquer l'ARN complet d'un secret dans eu-west-3."
  }
}

variable "alert_email" {
  type        = string
  description = "Adresse technique pour les alertes AWS Budgets et ACME."
  validation {
    condition     = can(regex("^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\.[A-Za-z]{2,63}$", var.alert_email))
    error_message = "Indiquer une adresse d'alerte valide."
  }
}

variable "monthly_usd" {
  type        = number
  description = "Seuil mensuel en USD pour le tag de coûts de la démo."
  validation {
    condition     = var.monthly_usd >= 1
    error_message = "Le seuil mensuel doit être d'au moins 1 USD."
  }
}

variable "api_image" {
  type        = string
  description = "Image publique de l'API épinglée par digest."
  validation {
    condition     = can(regex("^[a-zA-Z0-9._:/-]+@sha256:[a-f0-9]{64}$", var.api_image))
    error_message = "Utiliser une référence d'image par digest SHA-256."
  }
}

variable "web_image" {
  type        = string
  description = "Image publique du web épinglée par digest."
  validation {
    condition     = can(regex("^[a-zA-Z0-9._:/-]+@sha256:[a-f0-9]{64}$", var.web_image))
    error_message = "Utiliser une référence d'image par digest SHA-256."
  }
}

variable "caddy_image" {
  type        = string
  description = "Image publique de Caddy épinglée par digest."
  validation {
    condition     = can(regex("^[a-zA-Z0-9._:/-]+@sha256:[a-f0-9]{64}$", var.caddy_image))
    error_message = "Utiliser une référence d'image par digest SHA-256."
  }
}

variable "k3s_version" {
  type        = string
  default     = "v1.34.3+k3s1"
  description = "Version k3s installée sur le nœud."
  validation {
    condition     = can(regex("^v[0-9]+\\.[0-9]+\\.[0-9]+\\+k3s[0-9]+$", var.k3s_version))
    error_message = "Utiliser une version publiée complète de k3s."
  }
}

variable "demo_window" {
  type        = object({ start_hour = number, end_hour = number })
  default     = { start_hour = 8, end_hour = 18 }
  description = "Plage de démarrage manuel en semaine, en heure de Paris."
  validation {
    condition = (
      floor(var.demo_window.start_hour) == var.demo_window.start_hour &&
      floor(var.demo_window.end_hour) == var.demo_window.end_hour &&
      var.demo_window.start_hour >= 1 && var.demo_window.end_hour <= 23 &&
      var.demo_window.start_hour < var.demo_window.end_hour
    )
    error_message = "Choisir deux heures entières entre 1 et 23, dans l'ordre."
  }
}
