{{- define "intendant.redis.container" -}}
image: {{ .root.Values.redis.image | quote }}
command: ["/bin/sh", "-ec"]
args:
  - |
    case "$REDISCLI_AUTH" in
      ""|*[!0-9a-fA-F]*) echo "Mot de passe Redis hexadécimal attendu" >&2; exit 1 ;;
    esac
    umask 077

    printf 'save ""\nappendonly no\ndir /tmp\nrequirepass %s\n' "$REDISCLI_AUTH" > /tmp/redis.conf
    exec redis-server /tmp/redis.conf
env:
  {{- include "intendant.secretEnv" (dict "root" .root "name" "REDISCLI_AUTH" "key" "redis-password") | nindent 2 }}
livenessProbe:
  timeoutSeconds: 3
  exec:
    command: ["/bin/sh", "-ec", "test \"$(redis-cli ping)\" = PONG"]
readinessProbe:
  timeoutSeconds: 3
  exec:
    command: ["/bin/sh", "-ec", "test \"$(redis-cli ping)\" = PONG"]
volumeMounts:
  - { name: tmp, mountPath: /tmp }
{{- end -}}

{{- define "intendant.redis.volumes" -}}
{{- end -}}
