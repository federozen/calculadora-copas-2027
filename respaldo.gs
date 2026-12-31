// Liga y Copas 2027. Proyecto independiente, sin acceso a Drive, Gmail ni planillas.
// Ejecutar instalar una vez. doGet sólo devuelve el resumen deportivo ya guardado.
function instalar() {
  const resumen = actualizar();
  const existente = ScriptApp.getProjectTriggers().some(t => t.getHandlerFunction() === 'actualizar');
  if (!existente) ScriptApp.newTrigger('actualizar').timeBased().everyMinutes(5).create();
  console.log('Control cada cinco minutos. ' + resumen);
}

function doGet() {
  const datos = recuperar_() || {version:1, anio:2027, eventos:[], fallos:['sin consulta']};
  return ContentService.createTextOutput(JSON.stringify(datos)).setMimeType(ContentService.MimeType.JSON);
}

function recuperar_() {
  const p = PropertiesService.getScriptProperties().getProperties();
  if (!p.indice) return null;
  const {prefijo, cantidad} = JSON.parse(p.indice);
  const b64 = Array.from({length:cantidad}, (_,i)=>p[prefijo+i]).join('');
  const comprimido = Utilities.newBlob(Utilities.base64Decode(b64),'application/x-gzip');
  return JSON.parse(Utilities.ungzip(comprimido).getDataAsString('UTF-8'));
}

function guardar_(datos) {
  const tienda = PropertiesService.getScriptProperties();
  const ant = JSON.parse(tienda.getProperty('indice') || '{"prefijo":"a","cantidad":0}');
  const prefijo = ant.prefijo === 'a' ? 'b' : 'a';
  const blob = Utilities.newBlob(JSON.stringify(datos),'application/json','resultados.json');
  const b64 = Utilities.base64Encode(Utilities.gzip(blob).getBytes());
  const partes = b64.match(/.{1,7500}/g);
  if (partes.length>28) throw new Error('El corte excede el límite de almacenamiento.');
  const cambios = {};
  partes.forEach((parte,i)=>cambios[prefijo+i]=parte);
  tienda.setProperties(cambios);
  tienda.setProperty('indice', JSON.stringify({prefijo, cantidad:partes.length}));
  for (let i=0; i<ant.cantidad; i++) tienda.deleteProperty(ant.prefijo+i);
}

function tomar_(ev) {
  const c = ev.competitions[0];
  const st = c.status || ev.status;
  const tipo = st.type;
  const grupo = c.groups || c.group || ev.group || {};
  const grupo1 = Array.isArray(grupo) ? (grupo[0] || {}) : grupo;
  const fase = ev.season || {};
  const tramo = c.leg || ev.leg || '';
  const goles = v => v && typeof v==='object' ? (v.displayValue || v.value) : v;
  const equipos = c.competitors.map(x=>({
    homeAway:x.homeAway, score:goles(x.score), shootoutScore:goles(x.shootoutScore),
    team:{id:x.team.id, displayName:x.team.displayName || x.team.name,
          shortDisplayName:x.team.shortDisplayName, abbreviation:x.team.abbreviation}
  }));
  if (equipos.length!==2 || !/^\d+$/.test(ev.id)) return;
  return {id:String(ev.id), date:ev.date, season:{year:fase.year,slug:fase.slug},
    competitions:[{competitors:equipos, timeValid:c.timeValid===true,
      group:typeof grupo1==='string'?grupo1:(grupo1.name||grupo1.shortName||grupo1.abbreviation||''),
      altGameNote:c.altGameNote, leg:typeof tramo==='object'?(tramo.value||tramo.displayValue):tramo,
      status:{displayClock:st.displayClock,type:{name:tipo.name,state:tipo.state,completed:tipo.completed===true}}
    }]};
}

function actualizar() {
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(2000)) return 'Hay otra consulta en curso.';
  try {
    const ahora = new Date(), sello = ahora.toISOString();
    const dia = n => Utilities.formatDate(new Date(ahora.getTime()+n*86400000),'America/Argentina/Buenos_Aires','yyyyMMdd');
    if (dia(0)>'20280102') {
      ScriptApp.getProjectTriggers().filter(t=>t.getHandlerFunction()==='actualizar').forEach(t=>ScriptApp.deleteTrigger(t));
      return 'Fin de la cobertura 2027.';
    }
    const torneos={liga:'arg.1',ca:'arg.copa',lib:'conmebol.libertadores',sud:'conmebol.sudamericana',sa:'arg.supercopa',si:'arg.supercopa.internacional'};
    const previo = recuperar_();
    const registros = {};
    for (const r of previo?.eventos || []) {
      const tipo = r.ev.competitions[0].status.type;
      if (tipo.completed && Date.parse(r.ev.date)>=ahora.getTime()-4*86400000) registros[r.t+'-'+r.ev.id]=r;
    }
    const dias = [dia(0),dia(-1),dia(1)].filter(v=>v.startsWith('2027'));
    if (dia(0)<'20270101') dias.push('20270124');
    const trabajos = [];
    for (const d of dias) for (const t in torneos) trabajos.push({t,d});
    const urls = trabajos.map(({t,d})=>({
      url:'https://site.api.espn.com/apis/site/v2/sports/soccer/'+torneos[t]+'/scoreboard?dates='+d,
      muteHttpExceptions:true, headers:{Accept:'application/json'}
    }));
    const respuestas = urls.length ? UrlFetchApp.fetchAll(urls) : [];
    const fallos = new Set();
    const ok = new Set();
    respuestas.forEach((r,i)=>{
      const t=trabajos[i].t;
      try {
        if (r.getResponseCode()!==200) throw new Error('HTTP '+r.getResponseCode());
        const x=JSON.parse(r.getContentText());
        if (!Array.isArray(x.events)||!Array.isArray(x.leagues)||
            ((x.events.length || x.leagues.length) && !x.leagues.some(l=>l.slug===torneos[t]))) throw new Error('Torneo sin identificar');
        ok.add(t);
        for (const orig of x.events) {
          try {
            const ev=tomar_(orig);
            if (!ev || !/^2027-/.test(ev.date)) continue;
            const key=t+'-'+ev.id, anterior=registros[key];
            if (anterior?.ev.competitions[0].status.type.completed && !ev.competitions[0].status.type.completed) continue;
            registros[key]={t, ev, leido:sello};
          } catch (e) {fallos.add(t);}
        }
      } catch (e) {fallos.add(t); console.warn(t+' '+e.message);}
    });
    const eventos=Object.values(registros);
    const salida={version:1,anio:2027,consulta:sello,consultas:(previo?.consultas||0)+1,
      correctos:[...ok],fallos:[...fallos],eventos};
    guardar_(salida);
    const resumen=ok.size+' torneos con respuesta. '+eventos.length+' partidos. '+fallos.size+' torneos con incidencias.';
    console.log(resumen);
    return resumen;
  } finally {
    lock.releaseLock();
  }
}
