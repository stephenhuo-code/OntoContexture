{{- define "omnigent.labels" -}}
app.kubernetes.io/name: omnigent
app.kubernetes.io/part-of: contexture
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "omnigent.selector" -}}
app.kubernetes.io/name: omnigent
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{- define "omnigent.gatewayUrl" -}}
{{- .Values.gateway.url | default (printf "http://ai-gateway.%s.svc.cluster.local:8080" .Release.Namespace) -}}
{{- end }}

{{- define "omnigent.serverUrl" -}}
http://omnigent.{{ .Release.Namespace }}.svc.cluster.local
{{- end }}
