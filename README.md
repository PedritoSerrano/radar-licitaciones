# Radar de licitaciones TIC < 70.000 €

Cada día laborable, este proyecto localiza las **licitaciones públicas españolas de desarrollo web, software o IA con presupuesto base inferior a 70.000 € sin IVA** publicadas el día anterior. Lee sus pliegos y publica el resultado en una web estática con su Excel y su informe en Markdown.

Para cada licitación incluida responde, con cita de página del pliego:

1. **Qué piden**: el objeto, los entregables y la duración.
2. **Cuánto pagan**: el presupuesto con y sin IVA, el valor estimado y los lotes.
3. **Cómo se puntúa**: el baremo completo (precio y criterios técnicos, automáticos o con juicio de valor).
4. **Cuándo cierra**: la fecha y la hora límite de presentación.
5. **Encaje con Impulsax**, una agencia pequeña de desarrollo web y digitalización de pymes:
   - la solvencia económica y la técnica;
   - si piden clasificación;
   - el equipo exigido;
   - la subcontratación y los lotes;
   - una valoración Alto, Medio o Bajo, con su motivo.

Si un dato no está en los pliegos, se escribe **«No consta en pliegos»**. No se rellena nada por deducción.

- **Web:** https://pedritoserrano.github.io/radar-licitaciones/, generada en `docs/`.
- **Resultado del 24/11/2026**, con las 7 licitaciones revisadas a mano:
  - [Excel](resultado/licitaciones_2026-11-24.xlsx)
  - [Markdown](resultado/licitaciones_2026-11-24.md)
  - [Registro de trabajo y verificación](resultado/LOG.md)

---

## Arquitectura

```mermaid
flowchart LR
    subgraph Fuentes oficiales
        A[PLACSP sindicación 643<br/>perfiles del contratante]
        B[PLACSP sindicación 1044<br/>plataformas autonómicas agregadas]
    end
    A & B -->|ATOM: ZIP mensual o feed vivo<br/>caché data/raw| F[fetch_feeds.py]
    F --> P[parse_codice.py<br/>CODICE → dict<br/>dedup por id/updated]
    P --> R[filter.py<br/>fecha DOC_CN · CPV 72/48 + palabras clave<br/>· < 70.000 € sin IVA]
    R --> D[download_docs.py<br/>decisiones.json · PDF de pliegos<br/>caché data/pliegos]
    D --> X[extract_pliegos.py<br/>PyMuPDF + LLM opcional<br/>validación pydantic]
    X -->|data/extraccion/*.json| E[export.py<br/>xlsx · md · json]
    E --> W[export_web.py<br/>docs/index.html]
    E --> N[notificar.py<br/>Slack / correo opcional]
    C[(Buscador web PLACSP<br/>listado guardado)] -.contraste de cobertura.-> E
```

| Etapa | Fichero | Qué hace |
|---|---|---|
| Descarga | `src/fetch_feeds.py` | Fechas de más de 7 días: el ZIP mensual (y el del mes siguiente). Fechas recientes: el feed vivo, recorriendo `rel="next"` hasta pasar la fecha. Cada página se guarda una vez en `data/raw/`. Las peticiones son secuenciales y con pausa. |
| Parseo | `src/parse_codice.py` | Lee la entrada ATOM y el `ContractFolderStatus` (CODICE). Deduplica por `<id>` quedándose con el `<updated>` más reciente. |
| Filtro | `src/filter.py` | Fecha de publicación (primer `DOC_CN` en «Perfil del contratante»), temática (CPV 72\*/48\* o palabras clave en cuatro lenguas) e importe. Descarta los contratos menores. |
| Decisión y pliegos | `src/download_docs.py`, `config/decisiones.json` | Revisión de cada candidata (INCLUIDA/EXCLUIDA, con evidencia) y descarga de PCAP, PPT y anexos. |
| Extracción | `src/extract_pliegos.py`, `prompts/extraccion_pliego.md` | Texto con marcas de página. Si ya existe `data/extraccion/<exp>.json`, se reutiliza. Si no existe, o si el `updated` del feed cambió, y hay `ANTHROPIC_API_KEY`, la hace el LLM. Si no hay clave, sale «pendiente de extracción» con los datos del feed. |
| Cobertura | `src/cobertura.py` | Contrasta el feed con un listado guardado del buscador web de PLACSP: explica cada fila y comprueba que no falte ninguna. |
| Salida | `src/export.py`, `src/export_web.py` | Excel (hojas Resumen, Baremos, Detalle, Encaje, Descartadas, Metodología y Cobertura), Markdown, JSON y web estática sin dependencias externas. |
| Diario | `.github/workflows/diario.yml`, `src/fechas_diario.py`, `src/notificar.py` | Cron, caché, aviso y commit. |

---

## Ejecutarlo en local

Requiere Python 3.11 o superior.

```bash
pip install -r requirements.txt
python run.py --fecha 2026-11-24            # pipeline completo + regenera docs/
python -m http.server 8765 --directory docs # ver la web en http://localhost:8765
python -m pytest -q                         # tests del parser
```

Otras opciones:

- `--hasta-etapa fetch|parse|filter|docs|extract|export`: se detiene en esa etapa. Por ejemplo, `filter` deja las candidatas en `data/candidatas_<fecha>.json`.
- `--sin-zip`: fuerza el feed vivo.
- `--sin-web`: no regenera `docs/`.
- `python src/export_web.py`: regenera solo la web con todos los `resultado/licitaciones_*.json`.
- **Extracción automática con LLM** (opcional):
  - Con `export ANTHROPIC_API_KEY=...` se extraen las licitaciones nuevas.
  - `LLM_MODEL` es opcional y por defecto vale `claude-sonnet-5-5`.
  - Las extracciones existentes no se rehacen salvo que la licitación cambie en el feed.
- **Contraste de cobertura** (opcional): guarda el listado del buscador web de PLACSP del día como `data/raw/web_busqueda_placsp_<fecha>_<sufijo>.txt`.

La primera ejecución de una fecha antigua descarga el ZIP mensual de cada feed, que ocupa cientos de MB. Las siguientes ejecuciones usan la caché.

---

## Funcionamiento diario (GitHub Actions)

El workflow es `.github/workflows/diario.yml`:

1. **Cuándo:** de lunes a viernes a las 06:00 UTC (`cron: "0 6 * * 1-5"`). También se puede lanzar a mano desde *Actions → diario → Run workflow*, con una fecha opcional.
2. **Qué fechas:**
   - En automático procesa siempre los 3 días anteriores. Así, el lunes cubre viernes, sábado y domingo.
   - Si un feed llega con retraso, el día se vuelve a procesar al día siguiente. Se ha visto el 643 parado más de 3 días.
   - La metodología de cada día registra la última actualización vista en cada feed, y avisa si el día aún no está completo.
3. **Incremental e idempotente:**
   - `actions/cache` conserva `data/raw` (las páginas y ZIPs del feed) y `data/pliegos`.
   - Las extracciones de `data/extraccion/` están en el repositorio. Solo se rehacen si cambia el `updated` de la licitación en el feed.
   - La salida es determinista: el Excel y la web no llevan marcas de hora, así que procesar otra vez un día sin cambios produce los mismos bytes.
   - Solo se hace commit si hay diferencias.
4. **Publicación:** hace commit de `resultado/`, `docs/` y `data/extraccion/`. GitHub Pages sirve `docs/`.
5. **Aviso** (opcional y nunca bloqueante):
   - Si existe el secret `SLACK_WEBHOOK`, avisa por Slack.
   - Si existen `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` y `SMTP_TO`, avisa por correo. `SMTP_PORT` y `SMTP_FROM` son opcionales.
   - Si no hay ninguno, se omite.
6. **Sin clave de LLM:** se publican los datos del feed (importe, cierre y criterios de CODICE) marcados como **«pendiente de extracción»**.

### Activarlo

1. Sube el repositorio a GitHub (ver *Publicar en GitHub*).
2. *Settings → Pages*: *Deploy from a branch*, `main`, carpeta `/docs`.
3. *Settings → Actions → General → Workflow permissions*: *Read and write permissions*. El workflow ya declara `contents: write`.
4. Opcional, en *Settings → Secrets and variables → Actions*:
   - secrets `ANTHROPIC_API_KEY`, `SLACK_WEBHOOK` y `SMTP_*`;
   - variable `LLM_MODEL`.
5. Comprueba que funciona lanzándolo a mano desde *Actions → diario → Run workflow*.

### Publicar en GitHub

Requiere [GitHub CLI](https://cli.github.com/) con sesión iniciada (`gh auth login`). Desde la carpeta del proyecto:

```bash
git init -b main
git add .
git commit -m "Radar de licitaciones TIC < 70.000 €"
gh repo create radar-licitaciones --public --source . --remote origin --push
gh api -X POST "repos/{owner}/{repo}/pages" -f "source[branch]=main" -f "source[path]=/docs"
gh api -X PUT "repos/{owner}/{repo}/actions/permissions/workflow" -f default_workflow_permissions=write
gh secret set ANTHROPIC_API_KEY   # opcional: pide el valor por consola
gh workflow run diario.yml        # primera ejecución manual
```

`gh api` sustituye `{owner}` y `{repo}` por los del repositorio de la carpeta actual. Pages tarda uno o dos minutos en servir `https://pedritoserrano.github.io/radar-licitaciones/`.

---

## Limitaciones conocidas

- **Retraso del feed de PLACSP.**
  - A 04/12/2026, la última entrada del feed 643 era del 30/11 a las 20:07, mientras que el 1044 llegaba al 03/12.
  - La ventana de 3 días absorbe retrasos cortos. Uno más largo deja días incompletos, aunque queda anotado en la metodología.
- **Clasificación de candidatas.**
  - El filtro automático es amplio para no perder nada: en el 24/11 dio 48 candidatas, de las que quedaron 7.
  - La decisión final con evidencia está en `config/decisiones.json` y es manual.
  - En la ejecución desatendida, las candidatas no revisadas se **incluyen por defecto** («Sin revisar (inclusión por defecto)»). Pueden colarse falsos positivos (suministros, licencias o mantenimiento de hardware), pero no se pierde ninguna.
  - Cada una se marca en la web («⚠ Sin revisar») y en la columna de motivo del Excel.
  - Se añade una alerta automática si el primer anuncio es anterior al día (posible actualización), si el plazo del feed ya venció o si no tiene importe.
  - Ejemplo, prueba del 03/12: 22 candidatas, de las que 6 llevan alerta.
- **Extracción.**
  - La del 24/11 se hizo y verificó a mano: hay una comprobación aleatoria en `resultado/LOG.md`.
  - La del LLM se valida con un esquema, pero nadie la revisa.
  - Algunas fórmulas de precio vienen como imagen dentro del PDF, como en ICUB y Madrid. Sin un modelo con visión hay que transcribirlas a mano.
- **Encaje Impulsax.** Es una valoración frente a una rúbrica (`prompts/extraccion_pliego.md`, regla 10), no un análisis jurídico. Las cifras calculadas se marcan como «cálculo propio».
- **Cobertura.** El contraste con el buscador web necesita un listado guardado a mano: no se automatiza el scraping del buscador.
- **Alcance.**
  - Se excluyen los contratos menores (sindicación 1143).
  - El ámbito es el feed agregado de PLACSP. Si una plataforma autonómica dejara de publicar en el 1044, no se vería.
- **GitHub Actions.** El cron puede retrasarse en horas de carga. GitHub lo desactiva tras 60 días sin actividad en el repositorio.

---

## Hoja de ruta hacia un SaaS

1. **Clasificación asistida.**
   - El LLM propone INCLUIDA o EXCLUIDA con evidencia, en lugar de incluir por defecto.
   - Una persona confirma con un clic desde la ficha.
   - Las decisiones sirven de conjunto de evaluación.
2. **Perfiles por cliente.**
   - Cada cliente define sus CPV, palabras clave, importes, provincias y sus datos de solvencia: volumen de negocio, trabajos previos, certificados y equipo.
   - Con ellos, el encaje deja de ser una rúbrica genérica y pasa a ser «¿cumples o no?» requisito a requisito.
3. **Más fuentes.**
   - Contratos menores (1143).
   - TED para importes armonizados.
   - Boletines provinciales.
   - Perfiles autonómicos que no estén en el 1044, cada uno con su adaptador y una prueba de cobertura.
4. **Plataforma.**
   - Postgres en lugar de ficheros.
   - Una cola de trabajos (descarga, extracción y aviso) con reintentos.
   - Una API.
   - Panel con estados (en estudio, se presenta, descartada) y calendario de cierres.
5. **Valor añadido.**
   - Alertas por usuario.
   - Resumen go/no-go.
   - Borrador del DEUC y de la memoria técnica a partir del baremo.
   - Seguimiento de adjudicaciones: quién gana y a qué precio.
6. **Negocio.** Planes por número de perfiles y alertas, con prueba gratuita usando la propia web pública como escaparate.
