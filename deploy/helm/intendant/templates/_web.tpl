{{- define "intendant.web.container" -}}
image: {{ .root.Values.web.image | quote }}
imagePullPolicy: {{ .root.Values.web.pullPolicy }}
command: ["/usr/sbin/nginx", "-g", "daemon off;"]
livenessProbe:
  httpGet: { path: /, port: main }
readinessProbe:
  httpGet: { path: /, port: main }
volumeMounts:
  - { name: tmp, mountPath: /tmp }
  - name: config
    mountPath: /etc/nginx/conf.d/default.conf
    subPath: nginx.conf
    readOnly: true
  - name: config
    mountPath: /usr/share/nginx/html/intendant-config.js
    subPath: intendant-config.js
    readOnly: true
{{- end -}}

{{- define "intendant.web.volumes" -}}
- {{ include "intendant.component.config" . | nindent 2 | trim }}
{{- end -}}
