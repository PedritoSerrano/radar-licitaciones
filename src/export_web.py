"""Mini web estática en docs/ (GitHub Pages) a partir de resultado/licitaciones_<fecha>.json.

    python src/export_web.py            # todas las fechas que haya en resultado/
    python src/export_web.py --fecha 2026-11-24

Genera:
  docs/index.html                 página única (datos embebidos: funciona también abriéndola como fichero)
  docs/descargas/licitaciones_<fecha>.xlsx / .md / .json
  docs/.nojekyll
Sin dependencias externas (ni CDN): HTML + CSS + JS plano.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "resultado"
DOCS = ROOT / "docs"


def cargar(fechas: list[str] | None = None) -> list[dict]:
    out = []
    for p in sorted(RES.glob("licitaciones_*.json"), reverse=True):
        d = json.loads(p.read_text(encoding="utf-8"))
        if fechas and d["fecha"] not in fechas:
            continue
        out.append(d)
    return out


def generar(fechas: list[str] | None = None, docs: Path = DOCS) -> Path:
    datos = cargar(fechas)
    if not datos:
        raise SystemExit("No hay resultado/licitaciones_*.json: ejecuta antes run.py")
    (docs / "descargas").mkdir(parents=True, exist_ok=True)
    for d in datos:
        for ext in ("xlsx", "md", "json"):
            src = RES / f"licitaciones_{d['fecha']}.{ext}"
            if src.exists():
                shutil.copy2(src, docs / "descargas" / src.name)
    (docs / ".nojekyll").write_text("", encoding="utf-8")
    # Sin marcas de tiempo de reloj: misma entrada -> mismo HTML (el workflow solo hace commit si hay cambios)
    payload = json.dumps({"generado": max(d["fecha"] for d in datos), "dias": datos},
                         ensure_ascii=False).replace("</", "<\\/")
    html = PLANTILLA.replace("/*__DATOS__*/", payload)
    out = docs / "index.html"
    out.write_text(html, encoding="utf-8")
    return out


PLANTILLA = r"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Radar de licitaciones TIC &lt; 70.000 € · Impulsax</title>
<meta name="description" content="Licitaciones públicas españolas de desarrollo web, software e IA por debajo de 70.000 €, con pliegos analizados.">
<style>
:root{--bg:#f6f7f9;--card:#fff;--ink:#1d2430;--muted:#5d6878;--line:#e3e6eb;--brand:#1f3864;--brand2:#2f6fde;
--alto:#1b7f4b;--alto-bg:#dff3e7;--medio:#8a6100;--medio-bg:#fff1c7;--bajo:#a3262f;--bajo-bg:#fbe0e2;--r:10px}
*{box-sizing:border-box}html,body{margin:0}
body{font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--brand2)}
header{background:var(--brand);color:#fff;padding:22px 0 18px}
.wrap{max-width:1240px;margin:0 auto;padding:0 20px}
header h1{margin:0 0 4px;font-size:22px;letter-spacing:.2px}
header p{margin:0;opacity:.85;font-size:14px}
.hdr{display:flex;gap:16px;align-items:flex-end;justify-content:space-between;flex-wrap:wrap}
.hdr .ctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
select,input{font:inherit;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:#fff;color:var(--ink)}
header select{border-color:transparent}
.btn{display:inline-flex;gap:6px;align-items:center;padding:7px 12px;border-radius:8px;background:#fff;color:var(--brand);
text-decoration:none;font-weight:600;font-size:14px;border:1px solid transparent}
.btn.ghost{background:transparent;color:#fff;border-color:rgba(255,255,255,.45)}
main{padding:20px 0 40px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:16px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:14px 16px}
.kpi b{display:block;font-size:24px;line-height:1.2}.kpi span{color:var(--muted);font-size:13px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:16px 18px;margin-bottom:16px}
.card h2{font-size:17px;margin:0 0 10px}
.resumen{color:#2b3442;margin:0}
.grid2{display:grid;grid-template-columns:1.1fr .9fr;gap:16px}
.funnel .row{display:grid;grid-template-columns:minmax(150px,1.4fr) 2fr 70px;gap:10px;align-items:center;margin:6px 0;font-size:13.5px}
.bar{height:14px;border-radius:7px;background:linear-gradient(90deg,var(--brand2),#7aa7f0);min-width:3px}
.funnel .n{text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px}.filters input{flex:1;min-width:200px}
.tbl{width:100%;border-collapse:collapse;font-size:14px}
.tbl th{position:sticky;top:0;background:#eef1f5;text-align:left;padding:9px 10px;font-size:12.5px;text-transform:uppercase;
letter-spacing:.3px;color:#3b4656;cursor:pointer;user-select:none;white-space:nowrap}
.tbl th:after{content:" ↕";opacity:.35}.tbl th.asc:after{content:" ↑";opacity:1}.tbl th.desc:after{content:" ↓";opacity:1}
.tbl td{padding:10px;border-top:1px solid var(--line);vertical-align:top}
.tbl tr.r{cursor:pointer}.tbl tr.r:hover td{background:#f5f8ff}
.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.tit{font-weight:600}.sub{color:var(--muted);font-size:12.5px}
.sub.aviso{color:#9a5b00;margin-top:3px}
.pill{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:700}
.Alto{background:var(--alto-bg);color:var(--alto)}.Medio{background:var(--medio-bg);color:var(--medio)}
.Bajo{background:var(--bajo-bg);color:var(--bajo)}.pend{background:#eceff3;color:#59626f}
.tag{display:inline-block;padding:1px 7px;border-radius:6px;background:#eef1f5;font-size:12px;color:#3b4656}
.scroll{overflow:auto;max-width:100%}
details{border-top:1px solid var(--line);padding:8px 0}details summary{cursor:pointer;font-weight:600}
.meta dt{font-weight:600;margin-top:8px}.meta dd{margin:2px 0 0;color:#2b3442}
/* ficha */
#ficha{position:fixed;inset:0;background:rgba(15,22,35,.45);display:none;align-items:flex-start;justify-content:center;
padding:30px 12px;overflow:auto;z-index:10}
#ficha.on{display:flex}
.panel{background:#fff;border-radius:14px;max-width:960px;width:100%;padding:22px 24px;box-shadow:0 20px 60px rgba(0,0,0,.25)}
.panel h3{margin:0 0 4px;font-size:19px}.panel h4{margin:18px 0 6px;font-size:15px;color:var(--brand)}
.panel .x{float:right;border:0;background:#eef1f5;border-radius:8px;padding:6px 10px;cursor:pointer;font-size:14px}
.kv{display:grid;grid-template-columns:170px 1fr;gap:4px 14px;font-size:14px}.kv div:nth-child(odd){color:var(--muted)}
.cita{color:var(--muted);font-size:12.5px;font-style:italic;margin-top:4px}
.panel table{width:100%;border-collapse:collapse;font-size:13.5px}.panel th,.panel td{border-top:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}
.panel th{background:#f3f5f8}
footer{color:var(--muted);font-size:12.5px;text-align:center;padding:10px 0 30px}
@media (max-width:860px){.grid2{grid-template-columns:1fr}.kv{grid-template-columns:1fr}.kv div:nth-child(odd){margin-top:6px}
.tbl thead{display:none}.tbl,.tbl tbody,.tbl tr,.tbl td{display:block;width:100%}
.tbl tr.r{border:1px solid var(--line);border-radius:10px;margin-bottom:10px;padding:6px 4px;background:#fff}
.tbl td{border:0;padding:4px 10px}.tbl td[data-l]:before{content:attr(data-l)": ";color:var(--muted);font-size:12px}
.num{text-align:left}.funnel .row{grid-template-columns:1fr 70px}.funnel .bar{grid-column:1/-1;order:3}}
</style>
</head>
<body>
<header><div class="wrap hdr">
  <div><h1>Radar de licitaciones TIC &lt; 70.000 €</h1>
  <p>Desarrollo web, software e IA publicadas en PLACSP y plataformas autonómicas · pliegos leídos y citados</p></div>
  <div class="ctl"><label for="fecha" style="font-size:13px;opacity:.85">Día de publicación</label>
  <select id="fecha"></select>
  <a class="btn" id="dxlsx" href="#">⬇ Excel</a><a class="btn ghost" id="dmd" href="#">⬇ Informe MD</a></div>
</div></header>
<main class="wrap">
  <section class="kpis" id="kpis"></section>
  <section class="card"><h2>Resumen ejecutivo</h2><p class="resumen" id="resumen"></p></section>
  <section class="card">
    <h2>Licitaciones incluidas</h2>
    <div class="filters">
      <input id="q" type="search" placeholder="Buscar por expediente, órgano, título…" aria-label="Buscar">
      <select id="ffuente" aria-label="Fuente"><option value="">Todas las fuentes</option><option value="placsp">PLACSP</option><option value="agregadas">Autonómica</option></select>
      <select id="fenc" aria-label="Encaje"><option value="">Todo encaje</option><option>Alto</option><option>Medio</option><option>Bajo</option></select>
    </div>
    <div class="scroll"><table class="tbl" id="tbl"><thead><tr>
      <th data-k="expediente">Expediente</th><th data-k="titulo">Licitación</th><th data-k="sin" class="num">Sin IVA</th>
      <th data-k="con" class="num">Con IVA</th><th data-k="cierre">Cierre</th><th data-k="fuente">Fuente</th><th data-k="enc">Encaje</th>
    </tr></thead><tbody></tbody></table></div>
    <p class="sub" id="cuenta"></p>
  </section>
  <section class="grid2">
    <div class="card funnel"><h2>Embudo</h2><div id="embudo"></div><p class="sub" id="cob"></p></div>
    <div class="card"><h2>Metodología</h2><div id="metodo"></div></div>
  </section>
  <section class="card"><details><summary id="exsum">Candidatas descartadas tras revisión</summary>
    <div class="scroll"><table class="tbl" id="excl"><thead><tr><th>Expediente</th><th>Título</th><th>Motivo</th></tr></thead><tbody></tbody></table></div>
  </details></section>
</main>
<div id="ficha" role="dialog" aria-modal="true"><div class="panel" id="panel"></div></div>
<footer class="wrap" id="pie"></footer>
<script id="datos" type="application/json">/*__DATOS__*/</script>
<script>
const D=JSON.parse(document.getElementById('datos').textContent);
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const eur=x=>x==null?'—':new Intl.NumberFormat('es-ES',{style:'currency',currency:'EUR'}).format(x);
const fd=s=>s?s.split('-').reverse().join('/'):'—';
const cit=cs=>(cs||[]).map(c=>esc(c.documento)+(c.pagina?' p. '+esc(c.pagina):'')).join(' · ');
let dia=null,orden={k:'sin',dir:-1};
function fila(d){const e=d.extraccion||{},cp=e.cuanto_pagan||{},ci=e.cierre||{},en=e.encaje||{};
 return {d,e,sin:cp.importe_sin_iva??d.importe_sin_iva,con:cp.importe_con_iva??d.importe_con_iva,
 cierre:(ci.fecha||d.cierre_fecha||'')+' '+(ci.hora||(d.cierre_hora||'').slice(0,5)),enc:en.encaje_impulsax||'pendiente',
 fuente:d.fuente,expediente:d.expediente,titulo:d.titulo}}
function pintar(){
 const filas=dia.incluidas.map(fila);
 const tot=filas.reduce((a,f)=>a+(f.sin||0),0);
 const cnt=k=>filas.filter(f=>f.enc===k).length;
 const prox=filas.map(f=>f.cierre.trim()).filter(c=>c&&c>=dia.fecha).sort()[0];
 $('#kpis').innerHTML=[[filas.length,'licitaciones incluidas'],[eur(tot),'importe total sin IVA'],[prox?fd(prox.split(' ')[0]):'—','primer cierre'],
  [`<span class="pill Alto">${cnt('Alto')}</span> <span class="pill Medio">${cnt('Medio')}</span> <span class="pill Bajo">${cnt('Bajo')}</span>`,'encaje Alto · Medio · Bajo']]
  .map(([b,s])=>`<div class="kpi"><b>${b}</b><span>${s}</span></div>`).join('');
 $('#resumen').innerHTML=esc(dia.resumen).replace(/\*\*(.+?)\*\*/g,'<b>$1</b>');
 const max=Math.max(...dia.embudo.map(x=>x.n));
 $('#embudo').innerHTML=dia.embudo.map(x=>`<div class="row"><div>${esc(x.paso)}</div><div class="bar" style="width:${Math.max(1,Math.sqrt(x.n/max)*100)}%"></div><div class="n">${x.n.toLocaleString('es-ES')}</div></div>`).join('');
 const cob=Object.entries(dia.cobertura||{});
 $('#cob').innerHTML=cob.length?'Contraste con el buscador web de PLACSP: '+cob.map(([k,v])=>`${esc(k)}: <b>${v}</b>`).join(' · '):'';
 $('#metodo').innerHTML=Object.entries(dia.metodologia||{}).map(([s,kv])=>`<details><summary>${esc(s)}</summary><dl class="meta">${Object.entries(kv).map(([k,v])=>`<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl></details>`).join('');
 $('#exsum').textContent=`Candidatas descartadas tras revisión (${dia.excluidas.length}) · además ${dia.sobre_umbral} temáticas ≥ 70.000 €`;
 $('#excl tbody').innerHTML=dia.excluidas.map(x=>`<tr><td data-l="Expediente"><a href="${esc(x.link)}" target="_blank" rel="noopener">${esc(x.expediente)}</a></td><td data-l="Título">${esc((x.titulo||'').slice(0,160))}</td><td data-l="Motivo">${esc(x.motivo)}</td></tr>`).join('');
 $('#dxlsx').href=`descargas/licitaciones_${dia.fecha}.xlsx`;$('#dmd').href=`descargas/licitaciones_${dia.fecha}.md`;
 tabla(filas);
}
function tabla(filas){
 const q=$('#q').value.toLowerCase(),ff=$('#ffuente').value,fe=$('#fenc').value;
 let v=filas.filter(f=>(!q||[f.expediente,f.titulo,f.d.organo].join(' ').toLowerCase().includes(q))&&(!ff||f.fuente===ff)&&(!fe||f.enc===fe));
 v.sort((a,b)=>{const x=a[orden.k],y=b[orden.k];return (x>y?1:x<y?-1:0)*orden.dir});
 document.querySelectorAll('#tbl th').forEach(th=>th.className=(th.dataset.k===orden.k?(orden.dir>0?'asc':'desc'):'')+(['sin','con'].includes(th.dataset.k)?' num':''));
 $('#tbl tbody').innerHTML=v.map((f,i)=>`<tr class="r" data-i="${filas.indexOf(f)}" tabindex="0">
  <td data-l="Expediente"><span class="tag">${esc(f.expediente)}</span></td>
  <td><div class="tit">${esc(f.titulo.length>150?f.titulo.slice(0,150)+'…':f.titulo)}</div><div class="sub">${esc(f.d.organo)}</div>${(f.d.motivo||'').startsWith('Sin revisar')?`<div class="sub aviso" title="${esc(f.d.motivo)}">⚠ ${esc(f.d.motivo.replace('Sin revisar (inclusión por defecto)','Sin revisar').replace('. Revisar:',':'))}</div>`:''}</td>
  <td class="num" data-l="Sin IVA">${eur(f.sin)}</td><td class="num" data-l="Con IVA">${eur(f.con)}</td>
  <td data-l="Cierre">${fd(f.cierre.split(' ')[0])} ${esc(f.cierre.split(' ')[1]||'')}</td>
  <td data-l="Fuente">${f.fuente==='placsp'?'PLACSP':'Autonómica'}</td>
  <td data-l="Encaje"><span class="pill ${f.enc==='pendiente'?'pend':f.enc}">${esc(f.enc)}</span></td></tr>`).join('');
 $('#cuenta').textContent=`${v.length} de ${filas.length} · pulsa una fila para ver la ficha completa`;
 document.querySelectorAll('#tbl tr.r').forEach(tr=>{const o=()=>ficha(filas[+tr.dataset.i]);tr.onclick=o;tr.onkeydown=e=>{if(e.key==='Enter')o()}});
}
function ficha(f){
 const d=f.d,e=f.e,qp=e.que_piden||{},cp=e.cuanto_pagan||{},b=e.baremo||{},c=e.cierre||{},en=e.encaje;
 $('#panel').innerHTML=`<button class="x" onclick="cerrar()">Cerrar ✕</button>
 <h3 title="${esc(d.titulo)}">${esc(d.titulo.length>220?d.titulo.slice(0,220)+'…':d.titulo)}</h3><div class="sub">${esc(d.organo)} · Exp. <b>${esc(d.expediente)}</b> · <a href="${esc(d.link)}" target="_blank" rel="noopener">Ver en la plataforma ↗</a></div>
 <div style="margin-top:8px">${en?`<span class="pill ${en.encaje_impulsax}">Encaje ${en.encaje_impulsax}</span>`:'<span class="pill pend">pendiente de extracción</span>'}
 <span class="tag">${esc(d.procedimiento||'')}</span> <span class="tag">${esc(d.tipo_contrato||'')}</span> <span class="tag">CPV ${esc((d.cpv||[]).join(', '))}</span>
 <span class="tag">Extracción: ${esc(e.estado_extraccion)}</span></div>
 <h4>1 · Qué piden</h4><p style="margin:0">${esc(qp.resumen)}</p><div class="cita">${cit(qp.citas)}</div>
 <h4>2 · Cuánto pagan</h4><div class="kv">
  <div>Importe sin IVA</div><div><b>${eur(cp.importe_sin_iva)}</b></div><div>Importe con IVA</div><div>${eur(cp.importe_con_iva)}</div>
  <div>Valor estimado</div><div>${eur(cp.valor_estimado)}</div><div>Duración</div><div>${esc(cp.duracion)}</div>
  <div>Prórrogas</div><div>${esc(cp.prorrogas)}</div><div>Forma de pago</div><div>${esc(cp.forma_pago)}</div>
  ${cp.lotes?`<div>Lotes</div><div>${esc(cp.lotes)}</div>`:''}${cp.discrepancias_feed?`<div>Cruce con el feed</div><div>${esc(cp.discrepancias_feed)}</div>`:''}
 </div><div class="cita">${cit(cp.citas)}</div>
 <h4>3 · Baremo</h4><div class="scroll"><table><tr><th>Criterio</th><th>Puntos</th><th>Cómo se calcula</th><th>Tipo</th></tr>
  ${(b.criterios||[]).map(x=>`<tr><td>${esc(x.criterio)}</td><td class="num">${x.puntos??'—'}</td><td>${esc(x.como_se_calcula)}</td><td>${esc(x.tipo)}</td></tr>`).join('')}</table></div>
 <div class="kv" style="margin-top:8px"><div>Fórmula del precio</div><div><code>${esc(b.formula_precio)}</code>${b.variables_formula?'<br><span class="sub">'+esc(b.variables_formula)+'</span>':''}</div>
  <div>Baja anormal</div><div>${esc(b.anormalidad)}</div>${b.cruce_feed?`<div>Cruce con el feed</div><div>${esc(b.cruce_feed)}</div>`:''}</div>
 <div class="cita">${cit(b.citas)}</div>
 <h4>4 · Cierre</h4><div class="kv"><div>Fecha y hora</div><div><b>${fd(c.fecha||d.cierre_fecha)} ${esc(c.hora||'')}</b></div>
  <div>Dónde se presenta</div><div>${esc(c.lugar)}</div>${c.cruce_feed?`<div>Cruce con el feed</div><div>${esc(c.cruce_feed)}</div>`:''}</div>
 <div class="cita">${cit(c.citas)}</div>
 ${en?`<h4>Encaje con Impulsax</h4><p style="margin:0 0 6px">${esc(en.motivo_encaje)}</p><div class="kv">
  <div>Solvencia económica</div><div>${esc(en.solvencia_economica)}</div><div>Solvencia técnica</div><div>${esc(en.solvencia_tecnica)}</div>
  <div>Clasificación</div><div>${esc(en.clasificacion)}</div><div>Equipo requerido</div><div>${esc(en.equipo_requerido)}</div>
  <div>Subcontratación y lotes</div><div>${esc(en.subcontratacion_lotes)}</div></div><div class="cita">${cit(en.citas)}</div>`:''}
 ${e.notas?`<h4>Notas</h4><p style="margin:0">${esc(e.notas)}</p>`:''}
 <h4>Por qué está en la lista</h4><p style="margin:0">${esc(d.motivo)}</p>`;
 $('#ficha').classList.add('on');history.replaceState(null,'','#'+encodeURIComponent(d.expediente));
}
function cerrar(){$('#ficha').classList.remove('on');history.replaceState(null,'',location.pathname+location.search)}
$('#ficha').onclick=e=>{if(e.target.id==='ficha')cerrar()};document.onkeydown=e=>{if(e.key==='Escape')cerrar()};
function elegir(f){dia=D.dias.find(x=>x.fecha===f)||D.dias[0];const u=new URL(location);u.searchParams.set('fecha',dia.fecha);history.replaceState(null,'',u.pathname+u.search+u.hash);pintar()}
$('#fecha').innerHTML=D.dias.map(d=>`<option value="${d.fecha}">${fd(d.fecha)} · ${d.incluidas.length} lic.</option>`).join('');
$('#fecha').onchange=e=>elegir(e.target.value);
['#q','#ffuente','#fenc'].forEach(s=>$(s).oninput=()=>tabla(dia.incluidas.map(fila)));
document.querySelectorAll('#tbl th').forEach(th=>th.onclick=()=>{orden={k:th.dataset.k,dir:orden.k===th.dataset.k?-orden.dir:1};tabla(dia.incluidas.map(fila))});
$('#pie').innerHTML=`Datos hasta el día de publicación ${fd(D.generado)}, generados automáticamente a partir de los feeds oficiales de PLACSP (sindicaciones 643 y 1044). Datos de los pliegos con cita de documento y página. Verifica siempre en la plataforma antes de licitar.`;
// ?fecha=AAAA-MM-DD abre ese día (enlace directo); si no, el más reciente
const qf=new URLSearchParams(location.search).get('fecha');elegir(D.dias.some(d=>d.fecha===qf)?qf:D.dias[0].fecha);$('#fecha').value=dia.fecha;
const h=decodeURIComponent(location.hash.slice(1));if(h){const f=dia.incluidas.map(fila).find(x=>x.expediente===h);if(f)ficha(f)}
</script>
</body>
</html>
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", action="append", help="Limitar a estas fechas (por defecto, todas)")
    a = ap.parse_args()
    print(generar(a.fecha))
