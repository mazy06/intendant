{{- define "intendant.api.container" -}}
image: {{ .root.Values.image.reference | quote }}
imagePullPolicy: {{ .root.Values.image.pullPolicy }}
command: ["/bin/sh", "-ec"]
args:
  - |
    {{- if .root.Values.keycloak.demoAccounts }}
    pack="${INTENDANT_PACK_DIR:-packs/exemple-groupe}"
    intendant directory import "$pack" --scim "$pack/annuaire-demo"
    {{- end }}
    exec intendant serve --host 0.0.0.0
env:
  {{- include "intendant.secretEnv" (dict "root" .root "name" "INTENDANT_DB_PASSWORD" "key" "api-db-password") | nindent 2 }}
  {{- include "intendant.secretEnv" (dict "root" .root "name" "INTENDANT_REDIS_PASSWORD" "key" "redis-password") | nindent 2 }}
  - name: INTENDANT_DATABASE_URL
    value: "postgresql://intendant:$(INTENDANT_DB_PASSWORD)@{{ include "intendant.name" (dict "root" .root "name" "postgres") }}:5432/intendant"
  - name: INTENDANT_REDIS_URL
    value: "redis://:$(INTENDANT_REDIS_PASSWORD)@{{ include "intendant.name" (dict "root" .root "name" "redis") }}:6379"
  - name: INTENDANT_OIDC_ISSUER
    value: {{ printf "%s/auth/realms/intendant" (trimSuffix "/" .root.Values.publicOrigin) | quote }}
  - name: INTENDANT_OIDC_JWKS_URL
    value: "http://{{ include "intendant.name" (dict "root" .root "name" "keycloak") }}:8080/auth/realms/intendant/protocol/openid-connect/certs"
  {{- if .root.Values.bedrock.enabled }}
  - { name: INTENDANT_PACK_DIR, value: /run/intendant-pack/demo }
  - { name: INTENDANT_LLM_PROFILE, value: bedrock-demo }
  - { name: AWS_EC2_METADATA_DISABLED, value: "true" }
  - { name: AWS_CONFIG_FILE, value: /run/intendant-bedrock/config }
  - name: INTENDANT_DEMO_EXPIRES_AT
    value: {{ required "bedrock.demoExpiresAt requis pour la démo AWS" .root.Values.bedrock.demoExpiresAt | quote }}
  {{- end }}
  - name: OTEL_SDK_DISABLED
    value: "true"
livenessProbe:
  httpGet: { path: /health/live, port: main }
readinessProbe:
  httpGet: { path: /health, port: main }
  timeoutSeconds: 10
startupProbe:
  httpGet: { path: /health/live, port: main }
  periodSeconds: 3
  failureThreshold: 40
volumeMounts:
  - { name: tmp, mountPath: /tmp }
  {{- if .root.Values.bedrock.enabled }}
  - { name: pack, mountPath: /run/intendant-pack, readOnly: true }
  - { name: state, mountPath: /run/intendant-pack/demo/.intendant }
  - { name: bedrock, mountPath: /run/intendant-bedrock, readOnly: true }
  {{- else }}
  - { name: state, mountPath: /app/packs/exemple-groupe/.intendant }
  {{- end }}
{{- end -}}

{{- define "intendant.api.volumes" -}}
- name: state
  persistentVolumeClaim:
    claimName: {{ include "intendant.name" . }}
{{- if .root.Values.bedrock.enabled }}
- name: pack
  emptyDir: {}
- name: bedrock
  secret:
    secretName: {{ .root.Values.bedrock.credentialsSecret | quote }}
    defaultMode: 0440
{{- end }}
{{- end -}}

{{- define "intendant.api.init" -}}
- name: prepare-bedrock-pack
  image: {{ .root.Values.image.reference | quote }}
  imagePullPolicy: {{ .root.Values.image.pullPolicy }}
  command: ["/bin/sh", "-ec"]
  args:
    - |
      python -m intendant.bootstrap.prepare_bedrock_pack /app/packs/exemple-groupe /run/intendant-pack/demo
      mkdir -p /run/intendant-pack/demo/.intendant
  securityContext:
    {{- include "intendant.security" . | nindent 4 }}
  resources:
    {{- toYaml .root.Values.resources.api | nindent 4 }}
  volumeMounts:
    - { name: pack, mountPath: /run/intendant-pack }
{{- end -}}
