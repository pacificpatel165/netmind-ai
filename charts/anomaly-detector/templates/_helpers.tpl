{{/*
Standard Helm name/label helpers — no project-specific logic here,
this is the same boilerplate `helm create` scaffolds for any chart.
*/}}

{{- define "anomaly-detector.fullname" -}}
{{- .Chart.Name -}}
{{- end -}}

{{- define "anomaly-detector.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end -}}

{{- define "anomaly-detector.selectorLabels" -}}
app: {{ .Chart.Name }}
{{- end -}}
