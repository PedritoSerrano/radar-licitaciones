# Licitaciones TIC (desarrollo web, software e IA) < 70.000 € publicadas el 2026-12-04

## Resumen ejecutivo

El 2026-12-04 se publicaron **0 licitaciones** de desarrollo web, software o IA con presupuesto base de licitación inferior a 70.000 € sin IVA, por un total de 0,00 € sin IVA. Por origen: 0 de perfiles de PLACSP y 0 de plataformas autonómicas agregadas. El primer cierre es el —. Se revisaron 0 candidatas: 0 se excluyeron con evidencia (temática o fecha real de publicación) y 0 temáticas quedaron fuera por importe. Los 4 bloques de todas las incluidas se extrajeron de los pliegos, con cita. Encaje con Impulsax: .

### Embudo

| Paso | Nº |
|---|---:|
| Entradas descargadas (todas las versiones, ambos feeds) | 1797 |
| Licitaciones únicas (deduplicado por id) | 1752 |
| Publicadas ese día (primer DOC_CN en perfil) | 0 |
| Casos límite de fecha (DOC_CN repetido o solo PIN) revisados | 0 |
| Temática web/software/IA (CPV 72/48 o palabras clave) | 0 |
| Con importe sin IVA < 70.000 € (candidatas revisadas) | 0 |
| INCLUIDAS tras revisión manual con evidencia | 0 |

### Tabla general

| # | Expediente | Órgano | Título | Sin IVA | Con IVA | Cierre | Fuente | Encaje Impulsax |
|---:|---|---|---|---:|---:|---|---|---|

## Metodología

**Fuentes**

- *Feed PLACSP (perfiles):* Sindicación 643, licitacionesPerfilesContratanteCompleto3: ZIP mensual (y siguiente, parcial) + feed vivo como respaldo. Cabecera Accept: application/atom+xml y User-Agent de navegador (sin ello el WAF devuelve 'Request Rejected').
- *Feed plataformas autonómicas:* Sindicación 1044, PlataformasAgregadasSinMenores (Cataluña, Euskadi, Madrid, Andalucía, Galicia, Navarra, La Rioja…).
- *Contratos menores:* No se mezclan: la sindicación 1143 queda fuera y en 643/1044 se descarta el procedimiento 6.
- *TED/DOUE:* No aplica: por debajo de 70.000 € no hay obligación de publicar en el DOUE (los umbrales armonizados son muy superiores), salvo que el valor estimado con prórrogas supere el umbral (caso de 006_26001719, que por eso se anuncia también en el DOUE). Todo contrato del sector público español sale en PLACSP o en su plataforma autonómica, agregada en 1044.
- *Caché:* data/raw/ (ZIPs y páginas .atom). Descargas secuenciales con pausa; no se repite lo ya descargado.

**Reglas**

- *Fecha de publicación:* Primer DOC_CN del medio 'Perfil del contratante' (si no hay, el primer DOC_CN). Un DOC_CN repetido ese día (las autonómicas lo reemiten al actualizar) no cuenta como publicación nueva; esos casos límite se revisaron uno a uno.
- *Deduplicación:* Por <id> de entrada, con la versión de <updated> más reciente (se conserva también la primera).
- *Temática:* CPV 72* o 48*, o palabras clave en título, descripción y lotes (castellano, catalán, gallego y euskera). Después, revisión manual de cada candidata con evidencia: config/decisiones.json.
- *Importe:* Presupuesto base de licitación sin IVA < 70.000 €. Si otro criterio (con IVA o valor estimado) cambiaría el resultado, se indica en la columna de notas.
- *Clasificación:* Solo INCLUIDA o EXCLUIDA. Ante duda razonable, se incluye.
- *Extracción:* Texto de los PDF con PyMuPDF y marcas de página. Los 4 bloques se validan con pydantic (src/extract_pliegos.py) según prompts/extraccion_pliego.md. Sin dato: 'No consta en pliegos'.
- *Cruces:* Baremo frente a AwardingCriteria y cierre frente a TenderSubmissionDeadlinePeriod del feed, anotados en cada licitación.

**Cobertura**

- *Contraste con el buscador web:* No se contrastó (no hay listado del buscador web guardado).
- *Última actualización vista en el feed placsp:* 2026-11-30T20:07:41.554+01:00 (NO cubre el día completo: se reprocesará)
- *Última actualización vista en el feed agregadas:* 2026-12-03T18:41:56.664+01:00 (NO cubre el día completo: se reprocesará)


## Descartadas tras revisión (temática o fecha)

| Expediente | Título | Motivo |
|---|---|---|

Las 0 licitaciones temáticas de ese día con importe ≥ 70.000 € figuran en la hoja *Descartadas* del Excel.
