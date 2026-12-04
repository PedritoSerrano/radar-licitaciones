# Textos para el formulario


---

## a) ¿Cómo lo dejarías funcionando solo cada día, cómo meterías también las plataformas autonómicas o cómo lo convertirías en un SaaS?

Ya está funcionando: https://pedritoserrano.github.io/radar-licitaciones/

**Cada día.** GitHub Actions lo ejecuta de lunes a viernes a las 06:00 UTC:

1. Lee los feeds ATOM oficiales de PLACSP.
2. Filtra por fecha real (primer DOC_CN), CPV 72/48 más palabras clave e importe inferior a 70.000 €.
3. Descarga los pliegos y extrae los 4 bloques y el encaje con un LLM. La salida se valida con pydantic, lleva documento y página, y pone «No consta en pliegos» si falta el dato.
4. Publica Excel, Markdown y la web.

Es incremental (caché de feeds y pliegos; solo reextrae si cambia el `updated`) e idempotente: reprocesa los 3 días anteriores por el retraso del feed y solo hace commit si hay cambios. Avisa por Slack o correo si hay secrets.

**Autonómicas.** Ya entran a través de la sindicación 1044: 3 de las 7 del 24/11 vienen de ahí (Euskadi y Cataluña). Para una plataforma que no publique en la 1044, haría un adaptador con la misma salida y un test de cobertura contra su buscador. Es el que hoy aplico a PLACSP: 205 filas, ninguna sin encontrar.

**SaaS.**
- Cada cliente tendría su perfil: CPV, importes, zona y su solvencia real. Así el encaje sería «cumples / no cumples» para cada requisito.
- El LLM clasificaría y una persona revisaría con un clic.
- Postgres, una cola de trabajos, alertas y un calendario de cierres.
- Después, borradores del DEUC y de la memoria técnica.

---

## b) Guion del vídeo (3:30, 6 escenas)

| # | Tiempo | En pantalla | Locución (idea) |
|---|---|---|---|
| 1 | 0:00–0:25 | La web publicada: cabecera con los KPI (7 licitaciones, 265.776,52 € sin IVA, primer cierre el 09/12) y la tabla. | «El 24 de noviembre se publicaron 578 licitaciones en España. Solo 7 eran de web, software o IA por debajo de 70.000 €. Este sistema las encuentra, lee sus pliegos y te dice si te conviene presentarte.» |
| 2 | 0:25–1:00 | Sección *Embudo* de la web: 28.600 entradas, 23.445 únicas, 578 publicadas ese día, 99 de la temática, 48 candidatas y 7 incluidas. Después, la *Metodología* desplegada. | Fuentes oficiales (sindicaciones 643 y 1044), cabeceras para el WAF y ZIP mensual. La fecha real de publicación es el primer DOC_CN, porque las autonómicas lo reemiten en cada actualización. Las 41 excluidas tienen su evidencia en la hoja *Descartadas*. |
| 3 | 1:00–1:45 | Ficha de **CONMIX-0310/2026 (Reus)**: qué piden, cuánto pagan, baremo 67 + 13 + 20 con la fórmula del precio y cierre. Al lado, el PCAP abierto en la página 13 mostrando la misma fórmula. | «Cada dato lleva documento y página. Si algo no está en el pliego, lo dice. Además, se cruza con el feed: baremo frente a AwardingCriteria y cierre frente al plazo.» |
| 4 | 1:45–2:20 | En la web, el filtro *Encaje = Medio* deja 2 de 7. Ficha de **Calvià (Bajo)**: exige ser Partner Gold de Wolters Kluwer, ISO 9001/14001/27001 y ENS. Después, la hoja *Encaje* del Excel. | «Para una agencia como Impulsax, la pregunta no es solo qué sale, sino a qué llega. Solvencia, clasificación, equipo y subcontratación, con la cita del pliego y un motivo.» |
| 5 | 2:20–2:55 | Hoja *Cobertura*: 205 filas del buscador web, ninguna sin encontrar. Después, `LOG.md`: la comprobación aleatoria (semilla 20261124) de 3 licitaciones contra los PDF. | «Para no dejarse ninguna, he cruzado el resultado con el buscador oficial. Dos de las siete ni siquiera salen allí, porque su CPV no es 72 ni 48. Filtrar solo por CPV no basta.» |
| 6 | 2:55–3:30 | `diario.yml` en GitHub, una ejecución verde en *Actions*, el commit automático y el aviso de Slack. Para cerrar, la hoja de ruta SaaS del README. | «Funciona solo cada mañana, es incremental y no duplica nada. El siguiente paso es convertirlo en un producto, con perfiles por cliente y encaje requisito a requisito.» |

---

## c) Prompts clave de la conversación (resumidos)

**1. Fase 1, el reto.**

> Eres mi ingeniero de datos para el reto de Impulsax. Trabaja de forma autónoma, en español, ejecutando y verificando de verdad.
>
> Saca todas las licitaciones publicadas el 24/11/2026 en España de desarrollo web, software e IA con importe inferior a 70.000 € sin IVA. Para cada una:
> - expediente, órgano, título y enlace;
> - 4 bloques sacados de los pliegos: qué piden, cuánto pagan, baremo (con la fórmula del precio y la baja temeraria) y cierre (fecha, hora y dónde se presenta).
>
> Cada dato con su fuente. Si algo falta, «No consta en pliegos», nunca inventado. Solo INCLUIDA o EXCLUIDA; ante duda razonable, incluir.
>
> Usa los feeds ATOM oficiales de PLACSP (643 y 1044), con las cabeceras para el WAF y sin contratos menores, y caché, sin peticiones masivas.
>
> Muestra el embudo, contrasta la cobertura con el buscador web y cruza el baremo y el cierre con el feed.
>
> Entrega:
> - el Excel (Resumen, Baremos, Detalle, Descartadas y Metodología), el MD y un LOG con la verificación aleatoria de 3 licitaciones;
> - un pipeline en `src/` con `run.py --fecha`;
> - tests del parser y un prompt de extracción con JSON validado por pydantic.
>
> Nada hardcodeado. Para al terminar la fase 1 y resume.

**2. Fase 2, producto.**

> Encaje con Impulsax (agencia pequeña de web y Kit Digital): extrae del PCAP:
> - solvencia económica y técnica;
> - clasificación;
> - equipo;
> - subcontratación y lotes;
>
> con una valoración Alto, Medio o Bajo y su motivo citado, en el Excel (Resumen y hoja *Encaje*) y en el MD.
>
> Además:
> - Web estática en `docs/` con tabla filtrable, fichas, embudo, metodología y descargas.
> - Workflow diario (06:00 UTC, de lunes a viernes, y también manual): incremental e idempotente, con aviso opcional por Slack o SMTP. Sin clave de LLM, publica «pendiente de extracción».
> - README con arquitectura, limitaciones y hoja de ruta SaaS.
> - `.gitignore`, revisión de secretos y rutas, y los comandos para GitHub y Pages.
> - Estos textos.

**3. Prompt del propio sistema** (`prompts/extraccion_pliego.md`)

> A partir de los datos del feed y del texto de los pliegos, con marcas de página, devuelve un JSON que cumpla el esquema `Extraccion`.
>
> Reglas:
> - cada cifra con documento y página;
> - copia literal de la fórmula del precio y del umbral de anormalidad;
> - «No consta en pliegos» si el dato no aparece;
> - las cifras calculadas se marcan como «cálculo propio»;
> - el encaje se valora según una rúbrica:
>   - **Bajo:** hay un requisito excluyente (partner de un producto, ISO/ENS, solvencia por encima de unos 150.000 € u objeto de licencias).
>   - **Medio:** el terreno encaja, pero piden referencias o perfiles concretos.
>   - **Alto:** es el núcleo del negocio y está al alcance de un equipo de 3 a 10 personas.
