# Pipeline Guatecompras TIC

Genera un reporte diario de procesos de Guatecompras con:

- Estado: `Vigente`
- Modalidad: `Compra Directa con Oferta Electrónica (Art. 43 LCE Inciso b)`
- Tema: informática/TIC

## Paso 1: generar reporte local

```bash
python3 pipeline/guatecompras_report.py \
  --year 2026 \
  --month 6 \
  --report-date 2026-06-23
```

Salidas:

- `outputs/reporte_guatecompras_vigente_compra_directa_informatica_YYYY-MM-DD.csv`
- `outputs/reporte_guatecompras_vigente_compra_directa_informatica_YYYY-MM-DD.md`
- `outputs/reporte_guatecompras_vigente_compra_directa_informatica_YYYY-MM-DD.metadata.json`

## Paso 2: enviar por SMTP con adjuntos

Crear un archivo local de credenciales:

```bash
cp pipeline/.env.example pipeline/.env
```

Editar `pipeline/.env` y reemplazar `SMTP_PASSWORD` por la contraseña de aplicación.

Ejecutar:

```bash
python3 pipeline/guatecompras_report.py \
  --year 2026 \
  --month 6 \
  --report-date 2026-06-23 \
  --env-file pipeline/.env \
  --send-email \
  --to ewconsultingltda@gmail.com
```

Para Gmail/Google Workspace, `SMTP_PASSWORD` debe ser una contraseña de aplicación.

## Siguiente paso recomendado

## Opción gratis: GitHub Actions

El workflow está en:

```text
.github/workflows/guatecompras-report.yml
```

Corre todos los días a las `07:30` hora Guatemala y también se puede ejecutar manualmente con
`Run workflow`.

### Secretos requeridos en GitHub

En el repositorio:

`Settings` -> `Secrets and variables` -> `Actions` -> `New repository secret`

Crear:

```text
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=info@ew-consulting.org
SMTP_PASSWORD=APP_PASSWORD_DE_GOOGLE
SMTP_FROM=info@ew-consulting.org
SMTP_SSL=false
```

El correo se envía únicamente a:

```text
ewconsultingltda@gmail.com
```

### Ejecutar manualmente

En GitHub:

`Actions` -> `Guatecompras report` -> `Run workflow`

El workflow también guarda los archivos como artifact (`guatecompras-report`) aunque el envío
por correo falle.
