# Dashboard Operacional

Primera pantalla para consumir los endpoints normalizados:

- `GET /api/v1/shipments`
- `GET /api/v1/shipments/metrics`

Uso local:

```powershell
py -3.12 -m http.server 5175 -d dashboards\operational
```

Abrir:

```text
http://localhost:5175
```

Vista directa de documentos faltantes:

```text
http://localhost:5175/#missing
```

Por defecto consume `http://localhost:8000/api/v1`. Para cambiarlo, definir
`window.HL_API_BASE` antes de `app.js`.
