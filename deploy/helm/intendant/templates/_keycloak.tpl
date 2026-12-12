{{- define "intendant.keycloak.init" -}}
- name: prepare-keycloak
  image: {{ .root.Values.keycloak.image | quote }}
  command: ["/bin/bash", "-ec"]
  args:
    - |
      cp -r /opt/keycloak/. /distribution/
      /distribution/bin/kc.sh build --db=postgres --health-enabled=true --http-relative-path=/auth
  securityContext:
    {{- include "intendant.security" . | nindent 4 }}
  resources:
    {{- toYaml .root.Values.resources.keycloak | nindent 4 }}
  volumeMounts:
    - { name: tmp, mountPath: /tmp }
    - { name: distribution, mountPath: /distribution }
{{- end -}}

{{- define "intendant.keycloak.container" -}}
image: {{ .root.Values.keycloak.image | quote }}
command: ["/opt/keycloak/bin/kc.sh", "start", "--optimized", "--import-realm"]
env:
  - name: KC_HOSTNAME
    value: {{ printf "%s/auth" (trimSuffix "/" .root.Values.publicOrigin) | quote }}
  - { name: KC_HTTP_RELATIVE_PATH, value: /auth }
  - { name: KC_HTTP_ENABLED, value: "true" }
  - { name: KC_PROXY_HEADERS, value: xforwarded }
  - { name: KC_DB_USERNAME, value: keycloak }
  - { name: KC_BOOTSTRAP_ADMIN_USERNAME, value: admin }
  - name: KC_DB_URL
    value: "jdbc:postgresql://{{ include "intendant.name" (dict "root" .root "name" "postgres") }}:5432/keycloak"
  {{- include "intendant.secretEnv" (dict "root" .root "name" "KC_DB_PASSWORD" "key" "keycloak-db-password") | nindent 2 }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "KC_BOOTSTRAP_ADMIN_PASSWORD" "key" "keycloak-admin-password") | nindent 2 }}
  {{- if .root.Values.keycloak.demoAccounts }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "INTENDANT_LOCAL_ADMIN_PASSWORD" "key" "demo-admin-password") | nindent 2 }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "INTENDANT_DEMO_PASSWORD" "key" "demo-user-password") | nindent 2 }}
  {{- end }}
livenessProbe:
  httpGet: { path: /auth/health/live, port: 9000 }
readinessProbe:
  httpGet: { path: /auth/health/ready, port: 9000 }
startupProbe:
  httpGet: { path: /auth/health/started, port: 9000 }
  periodSeconds: 5
  failureThreshold: 60
volumeMounts:
  - { name: tmp, mountPath: /tmp }
  - { name: distribution, mountPath: /opt/keycloak, readOnly: true }
  - { name: data, mountPath: /opt/keycloak/data }
  - name: config
    mountPath: /opt/keycloak/data/import
    readOnly: true
    subPath: realm
{{- end -}}

{{- define "intendant.keycloak.volumes" -}}
- name: distribution
  emptyDir: {}
- name: data
  emptyDir: {}
- name: config
  configMap:
    name: {{ include "intendant.name" (dict "root" .root "name" "config") }}
    items:
      - key: intendant-realm.json
        path: realm/intendant-realm.json
{{- end -}}
