{{- define "intendant.postgres.container" -}}
image: {{ .root.Values.postgres.image | quote }}
env:
  - { name: POSTGRES_USER, value: postgres }
  - { name: PGDATA, value: /var/lib/postgresql/data/pgdata }
  {{- include "intendant.secretEnv" (dict "root" .root "name" "POSTGRES_PASSWORD" "key" "postgres-password") | nindent 2 }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "INTENDANT_DB_PASSWORD" "key" "api-db-password") | nindent 2 }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "KEYCLOAK_DB_PASSWORD" "key" "keycloak-db-password") | nindent 2 }}
readinessProbe:
  timeoutSeconds: 3
  exec:
    command: ["pg_isready", "-h", "127.0.0.1", "-U", "postgres", "-d", "intendant"]
livenessProbe:
  timeoutSeconds: 3
  exec:
    command: ["pg_isready", "-h", "127.0.0.1", "-U", "postgres"]
startupProbe:
  timeoutSeconds: 3
  exec:
    command: ["pg_isready", "-h", "127.0.0.1", "-U", "postgres"]
  periodSeconds: 3
  failureThreshold: 40
volumeMounts:
  - { name: tmp, mountPath: /tmp }
  - { name: socket, mountPath: /var/run/postgresql }
  - { name: data, mountPath: /var/lib/postgresql/data }
  - name: config
    mountPath: /docker-entrypoint-initdb.d/01-intendant.sh
    subPath: 01-intendant.sh
    readOnly: true
{{- end -}}

{{- define "intendant.postgres.volumes" -}}
- name: data
  persistentVolumeClaim:
    claimName: {{ include "intendant.name" . }}
- name: socket
  emptyDir: {}
- {{ include "intendant.component.config" . | nindent 2 | trim }}
{{- end -}}
