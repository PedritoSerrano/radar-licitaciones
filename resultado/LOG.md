# LOG – Fase 1 (licitaciones TIC < 70.000 € publicadas el 24/11/2026)

## Cronología (hora local del equipo, 04/12/2026)

| Hora | Qué |
|---|---|
| 11:32 | Arranque. Prueba del feed vivo de PLACSP: sin `Accept: application/atom+xml` y User-Agent de navegador, el WAF devuelve HTML «Request Rejected». |
| 11:33–11:45 | Feed vivo 643 y 1044. Paginar hacia atrás hasta el 24/11 supone cientos de páginas; se cambia a los ZIP mensuales oficiales. |
| 11:43–11:56 | Descarga de los ZIP de noviembre (643 de 192 MB y 1044 de 14 MB) y de los de diciembre (parciales). Parser de cabeceras ZIP locales que tolera ficheros truncados. |
| 11:46 | Búsqueda en el buscador web de PLACSP (24/11/2026, CPV 72 y 48): 205 filas guardadas en `data/raw/`. |
| 11:47–11:58 | `parse_codice.py`, `filter.py`, tests (5 pasan) y prompt de extracción con esquema pydantic. |
| 11:58–12:05 | Revisión manual de las 48 candidatas, con evidencia en `config/decisiones.json`. Contraste de cobertura. |
| 12:05–12:17 | Descarga de pliegos y extracción de los 4 bloques de las 7 incluidas, con documento y página. |
| 12:17–12:20 | Ejecución completa de `python run.py --fecha 2026-11-24` y exportación. |

Tiempo total aproximado: **50 minutos de reloj**. De ellos, unos 15 se fueron en descargas: el ZIP de 192 MB y los reintentos del servidor.

## Problemas y cómo se resolvieron

| # | Problema | Solución |
|---|---|---|
| 1 | El WAF de PLACSP rechaza peticiones sin cabeceras de navegador. | Sesión `requests` con User-Agent de navegador y `Accept: application/atom+xml,*/*`. Se detecta la página «Request Rejected» y se reintenta con espera creciente. |
| 2 | El feed vivo solo se recorre hacia atrás: llegar al 24/11 cuesta cientos de peticiones. | Se usan los ZIP mensuales oficiales (`sindicacion_643/…Completo3_AAAAMM.zip`, `sindicacion_1044/…SinMenores_AAAAMM.zip`) y del feed vivo solo la cabecera. |
| 3 | La descarga del ZIP de 192 MB se cortó (timeout) y el servidor ignora `Range`. | `zip_pages()` lee las cabeceras locales del ZIP y extrae lo que haya aunque el fichero esté truncado. Después se descargó entero. |
| 4 | El sello del nombre de página (`AAAAMMDD_HHMMSS`) indica cuándo se generó, no la fecha de su contenido. Filtrar por ese sello era incorrecto. | Se toman todas las páginas con sello ≥ día−1 y hasta día+15. Así entran las versiones más recientes de cada entrada. |
| 5 | Las plataformas autonómicas reemiten un `DOC_CN` en cada actualización, y aparecían licitaciones antiguas como «publicadas el 24». | Regla: la fecha de publicación es el primer `DOC_CN` en el medio «Perfil del contratante». Los `DOC_CN` repetidos ese día van a casos límite (255), revisados con evidencia (14 candidatas descartadas por fecha). |
| 6 | Se suponía que el ZIP de diciembre daba 404. | Sí existe, parcial. Se usa también para obtener las versiones más recientes. |
| 7 | Rutas de más de 260 caracteres en Windows. | Nombres de página, carpetas de expediente (24 caracteres) y ficheros (14) acortados. |
| 8 | Doble extensión `.pdf.pdf`, y la caché confundía `.txt` con documentos. | Se limpia la extensión del nombre y se excluyen `.txt` y `.json` de la comprobación de caché. |
| 9 | La consola cp1252 rompía al imprimir. | `PYTHONIOENCODING=utf-8`. |
| 10 | Los documentos «General» de PLACSP (`docAccCmpnt`) devuelven HTTP 500 siempre, y con 6 reintentos alargaban la ejecución. | Un solo intento para esos documentos (no son pliegos) y se anota el error en el manifest. |
| 11 | En 2026-02 (Mobility Lab), el PCAP remite a un «Cuadro de Características» que no está en el feed. | Se localizó en la ficha del perfil de Euskadi (`descargarFichero('6562009')`), se registró como `documentos_extra` en `decisiones.json` y se descargó con el mismo código. |
| 12 | En ICUB y Madrid, la fórmula del precio es una imagen dentro del PDF. | Se renderizó la página con PyMuPDF y se transcribió. Se indica en la cita. |
| 13 | Los feeds de la Plataforma de Contractació Pública de Catalunya no traen `AwardingCriteria` ni importe con IVA. | Ambos datos salen del pliego. Así se indica en el cruce. |
| 14 | Una candidata real (2026-02, «gestión del entorno digital») no la recogían las palabras clave. | Barrido amplio de las 578 licitaciones del día. Se añadieron «entorno digital» y «digitalización» a `filter.py`, y ahora sale por código, no a mano. |

## Contraste de cobertura con el buscador web de PLACSP

Búsqueda: fecha de publicación del 24/11/2026 al 24/11/2026, CPV 72000000 y 48000000. Resultado: **205 filas**. Todas se localizan en el feed y se explican; ninguna queda como «NO ENCONTRADO»:

| Categoría | Filas |
|---|---:|
| No es una licitación nueva ese día (adjudicación, formalización, modificación, desistimiento…) | 128 |
| Licitación publicada otro día (ese día solo hubo actualización, rectificación o PIN) | 33 |
| En la lista de candidatas | 24 |
| Publicada ese día pero ≥ 70.000 € sin IVA | 20 |

De las 7 incluidas, 5 aparecen en el buscador web. Las otras 2 no salen porque no llevan CPV 72/48 (filtro de la búsqueda web): Madrid 300/2026/00590 (CPV 30211300) y Mobility Lab 2026-02 (CPV 79340000). Las dos entran por palabras clave en el feed. Esto confirma que el filtro solo por CPV no basta. El detalle fila a fila está en la hoja *Cobertura* del Excel.

## Verificación manual de 3 licitaciones al azar contra los PDF

Muestra: `random.seed(20261124); random.sample(incluidas, 3)` → **CONMIX-0310/2026, 2026-02, 006_26001719**. Se buscaron en el texto de cada PDF los importes extraídos y se revisaron a mano los criterios y la fórmula en las páginas citadas.

| Expediente | Comprobación | Resultado |
|---|---|---|
| CONMIX-0310/2026 (Reus) | 28.181,76 / 34.099,93 / 33.818,11 € | Los tres en PCAP p. 5 ✔ |
| | Baremo 67 + 13 + 20 y fórmula `Pmax·(IMax−Ov)/(IMax−Om)` | PCAP p. 13 ✔ |
| | Cierre: 10 días hábiles, sin hora | PCAP p. 18 ✔. Cuenta propia: 09/12, igual que el feed |
| 2026-02 (Mobility Lab) | 42.000 € sin IVA, 50.820 € con IVA | Cuadro p. 1-2 y ficha p. 1 ✔ |
| | Valor estimado 84.000 € | Cuadro p. 1 ✔. **Diferencia con feed y ficha (42.000 €)**: se toma el pliego y se anota |
| | 50 / 15 / 30 / 5 y `P = 50·B0/BMáx` | Cuadro p. 6-8 ✔ |
| | Cierre: 15 días naturales → 09/12 | Cuadro p. 4 ✔, ficha p. 8 ✔, feed ✔ |
| 006_26001719 (ICUB) | 57.953,80 / 70.124,10 € | PCAP p. 1 ✔ |
| | Valor estimado 278.178,24 € | PCAP p. 6 ✔ |
| | 45 de juicio de valor (15 + 15 + 15) y 55 automáticos (25 + 10 + 10 + 10) | PCAP p. 17-23 ✔ |
| | Fórmula (imagen) | Página 21 renderizada ✔ |
| | Cierre a las 12:00 | PCAP p. 14 ✔ y feed (28/12/2026) ✔ |

No apareció ningún error de extracción en la muestra.

## Incidencias de los pliegos (no son errores del proceso)

- **Burgos 2026000129/SERV/HAC:** el PCAP da 30.942 € en el texto y 30.492 € en su tabla; feed y cálculo dan 30.492 €. Su fórmula `Pi = Pmax·(Ofx/Ofi)` sobre porcentajes de baja, tal como está escrita, puntúa al revés.
- **Santander 310/26:** el baremo de entornos on-premise no puntúa el caso de exactamente 5 entornos.
- **Madrid 300/2026/00590:** en el apartado 15 aparece un «7,5 puntos» arrastrado del 14. El pliego no fija la fecha de cierre (remite al anuncio), así que se toma del feed.
- **ICUB 006_26001719:** presupuesto base de 57.953,80 € (< 70k), pero valor estimado de 278.178,24 € (con 3 prórrogas y modificaciones). Se incluye con el criterio del enunciado (sin IVA) y se marca.
- **Calvià 2026-065:** con IVA son 73.144,50 € (> 70k). Se incluye con el criterio sin IVA y se marca.

## Limitaciones conocidas

- Los 4 bloques de las 7 incluidas se extrajeron leyendo los pliegos en esta sesión, con ayuda de `src/leer_pliego.py`, que muestra los pasajes con documento y página. El resultado se guardó en `data/extraccion/*.json`, validado con el modelo pydantic `Extraccion`. En ejecuciones nuevas, `extract_pliegos.py` llama al LLM si existe `ANTHROPIC_API_KEY`; si no, marca la licitación como «pendiente de extracción» con los datos del feed.
- La clasificación temática final es un juicio razonado guardado en `config/decisiones.json`. El código aplica esas decisiones; una candidata sin decisión entra por defecto y se avisa en el log.
- El listado del buscador web se capturó a mano (navegador) y se guardó como fichero. El contraste sí es código (`src/cobertura.py`).
