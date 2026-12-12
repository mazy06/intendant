{{- define "intendant.name" -}}
{{- printf "%s-%s" .root.Release.Name .name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "intendant.selector" -}}
app.kubernetes.io/instance: {{ .root.Release.Name | quote }}
app.kubernetes.io/component: {{ .name | quote }}
{{- end -}}

{{- define "intendant.security" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
{{- end -}}

{{- define "intendant.secretEnv" -}}
- name: {{ .name }}
  valueFrom:
    secretKeyRef:
      name: {{ required "existingSecret doit désigner un Secret existant" .root.Values.existingSecret | quote }}
      key: {{ .key }}
{{- end -}}

{{- define "intendant.component.config" -}}
name: config
configMap:
  name: {{ include "intendant.name" (dict "root" .root "name" "config") }}
{{- end -}}
