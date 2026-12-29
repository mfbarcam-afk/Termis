// Termis: la parte que vive en tu hoja de cálculo
// 1) Pega este código en Extensiones > Apps Script de una hoja nueva
// 2) Escribe tu nombre aquí abajo y ejecuta la función "preparar" una vez
// 3) Implementa como aplicación web
const NOMBRE = "";  // para el saludo del parte, por ejemplo "Ana"
const ZONA = "Europe/Madrid";
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
               "agosto", "septiembre", "octubre", "noviembre", "diciembre"];

function doPost(e) {
  const datos = JSON.parse(e.postData.contents);
  const clave = PropertiesService.getScriptProperties().getProperty("CLAVE");

  // Si la clave no coincide, no se hace nada
  if (!clave || datos.clave !== clave) {
    return salida("Clave incorrecta");
  }

  const hoja = SpreadsheetApp.getActiveSpreadsheet().getSheetByName("Movimientos");

  // Petición de resumen: se calcula y se devuelve el texto
  if (datos.accion === "resumen") {
    return salida(calcularResumen(hoja, datos.periodo));
  }

  // Petición de borrar: quita la última fila y dice cuál era
  if (datos.accion === "borrar") {
    return salida(borrarUltimo(hoja));
  }

  // Petición de presupuestos: se devuelve el estado del mes
  if (datos.accion === "presupuesto") {
    return salida(textoPresupuesto(hoja));
  }

  // Parte del día, para /hoy
  if (datos.accion === "hoy") {
    const libro = hoja.getParent();
    return salida(textoParte(libro, hoyEnMadrid()));
  }

  // Parte y recordatorios, para el avisador
  if (datos.accion === "avisos") {
    return salida(JSON.stringify(datosAvisos(hoja.getParent())));
  }

  // Un día concreto y el último movimiento (sin borrarlo)
  if (datos.accion === "dia") {
    const fecha = leerFecha(datos.fecha);
    return salida(fecha ? textoParte(hoja.getParent(), fecha, true) : "Fecha no válida.");
  }
  if (datos.accion === "ultimo") {
    return salida(textoUltimo(hoja));
  }

  // Datos para la predicción de fin de mes
  if (datos.accion === "prediccion") {
    return salida(JSON.stringify(datosPrediccion(hoja)));
  }

  // Entrenador
  if (datos.accion === "entreno") {
    return salida(JSON.stringify(datosEntreno(hoja.getParent())));
  }
  if (datos.accion === "entreno_apuntar") {
    return salida(apuntarEntreno(hoja.getParent(), datos));
  }

  // Plan de estudio
  if (datos.accion === "estudio") {
    return salida(JSON.stringify(datosEstudio(hoja.getParent())));
  }
  if (datos.accion === "estudio_hecho") {
    return salida(apuntarEstudio(hoja.getParent(), datos));
  }

  // Recordatorios desde Telegram
  if (datos.accion === "recordar") {
    return salida(anadirRecordatorio(hoja.getParent(), datos));
  }
  if (datos.accion === "listar") {
    return salida(textoPendientes(hoja.getParent()));
  }
  if (datos.accion === "quitar") {
    return salida(quitarRecordatorio(hoja.getParent(), Number(datos.numero)));
  }

  // Cualquier otra cosa que no sea un gasto o un ingreso no se apunta
  if (datos.tipo !== "Gasto" && datos.tipo !== "Ingreso") {
    return salida("Orden desconocida");
  }

  const importe = Number(datos.importe);
  if (!(importe > 0 && importe < 1000000)) {
    return salida("Datos no válidos.");
  }
  // El apóstrofo guarda los textos como texto, nunca como fórmula
  hoja.appendRow([new Date(), datos.tipo, importe, "'" + String(datos.concepto || ""),
                  "'" + String(datos.categoria || "")]);
  // Tras apuntar un gasto, avisa si se acerca o supera el presupuesto
  let aviso = "";
  if (datos.tipo === "Gasto") {
    aviso = avisoPresupuesto(hoja, datos.categoria);
  }
  return salida(aviso ? "OK\n" + aviso : "OK");
}

function salida(texto) {
  return ContentService.createTextOutput(texto);
}

function calcularResumen(hoja, periodo) {
  // Fecha de hoy en España, como texto: 2026-12-06
  const hoy = Utilities.formatDate(new Date(), ZONA, "yyyy-MM-dd");
  const [a, m, d] = hoy.split("-").map(Number);

  // Desde cuándo se cuenta y cómo se titula
  let inicio, titulo;
  if (periodo === "semana") {
    const diasDesdeLunes = (new Date(Date.UTC(a, m - 1, d)).getUTCDay() + 6) % 7;
    const lunes = new Date(Date.UTC(a, m - 1, d - diasDesdeLunes));
    inicio = lunes.toISOString().slice(0, 10);
    titulo = "Semana del " + lunes.getUTCDate() + " de " + MESES[lunes.getUTCMonth()] +
             " al " + d + " de " + MESES[m - 1];
  } else {
    inicio = hoy.slice(0, 8) + "01";
    titulo = MESES[m - 1][0].toUpperCase() + MESES[m - 1].slice(1) + " " + a;
  }

  // Recorre las filas y suma (la primera fila son los encabezados)
  let ingresos = 0;
  let gastos = 0;
  const porCategoria = {};
  const filas = hoja.getDataRange().getValues().slice(1);
  for (const fila of filas) {
    if (!(fila[0] instanceof Date)) continue;
    const dia = Utilities.formatDate(fila[0], ZONA, "yyyy-MM-dd");
    if (dia < inicio || dia > hoy) continue;
    const importe = Number(fila[2]);
    if (isNaN(importe)) continue;
    if (fila[1] === "Ingreso") {
      ingresos += importe;
    } else if (fila[1] === "Gasto") {
      gastos += importe;
      const categoria = fila[4] || "sin categoría";
      porCategoria[categoria] = (porCategoria[categoria] || 0) + importe;
    }
  }

  // Monta el texto, con las categorías de mayor a menor gasto
  const lineas = [titulo,
                  "Ingresos: " + euros(ingresos),
                  "Gastos: " + euros(gastos),
                  "Saldo: " + euros(ingresos - gastos)];
  const categorias = Object.keys(porCategoria).sort((x, y) => porCategoria[y] - porCategoria[x]);
  if (categorias.length > 0) {
    lineas.push("", "Gastos por categoría:");
    for (const c of categorias) {
      lineas.push(c + ": " + euros(porCategoria[c]));
    }
  }
  return lineas.join("\n");
}

// Escribe un número como 1.234,50 €
function euros(n) {
  n = Math.round(n * 100) / 100;
  const [entera, decimales] = Math.abs(n).toFixed(2).split(".");
  return (n < 0 ? "-" : "") + entera.replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + decimales + " €";
}

// Borra la última fila de Movimientos y devuelve lo que ha borrado
function borrarUltimo(hoja) {
  const ultima = hoja.getLastRow();
  if (ultima < 2) return "No hay nada que borrar.";
  const fila = hoja.getRange(ultima, 1, 1, 5).getValues()[0];
  hoja.deleteRow(ultima);
  return "Borrado: " + fila[1] + " de " + euros(Number(fila[2])) + " (" + (fila[4] || fila[3]) + ")";
}

// Lee la pestaña Presupuestos: categoría y límite mensual
function limites(hoja) {
  const pestana = hoja.getParent().getSheetByName("Presupuestos");
  const resultado = {};
  if (!pestana) return resultado;
  for (const fila of pestana.getDataRange().getValues().slice(1)) {
    const categoria = String(fila[0]).trim().toLowerCase();
    const limite = Number(fila[1]);
    if (categoria && limite > 0) resultado[categoria] = limite;
  }
  return resultado;
}

// Suma lo gastado este mes en cada categoría
function gastosDelMes(hoja) {
  const hoy = Utilities.formatDate(new Date(), ZONA, "yyyy-MM-dd");
  const inicio = hoy.slice(0, 8) + "01";
  const total = {};
  for (const fila of hoja.getDataRange().getValues().slice(1)) {
    if (!(fila[0] instanceof Date) || fila[1] !== "Gasto") continue;
    const dia = Utilities.formatDate(fila[0], ZONA, "yyyy-MM-dd");
    const importe = Number(fila[2]);
    if (dia < inicio || dia > hoy || isNaN(importe)) continue;
    const categoria = fila[4] || "sin categoría";
    total[categoria] = (total[categoria] || 0) + importe;
  }
  return total;
}

// Aviso al llegar al 80 % del límite o pasarse
function avisoPresupuesto(hoja, categoria) {
  const limite = limites(hoja)[categoria];
  if (!limite) return "";
  const gastado = gastosDelMes(hoja)[categoria] || 0;
  const porcentaje = Math.round(gastado / limite * 100);
  const detalle = euros(gastado) + " de " + euros(limite) + " (" + porcentaje + " %)";
  if (gastado > limite) return "Aviso: te has pasado en " + categoria + ": " + detalle;
  if (porcentaje >= 80) return "Aviso: te acercas al límite en " + categoria + ": " + detalle;
  return "";
}

// Texto para /presupuesto
function textoPresupuesto(hoja) {
  const limite = limites(hoja);
  const categorias = Object.keys(limite);
  if (categorias.length === 0) return "No hay presupuestos. Rellena la pestaña Presupuestos.";
  const gastado = gastosDelMes(hoja);
  const lineas = ["Presupuestos del mes"];
  for (const c of categorias) {
    const g = gastado[c] || 0;
    lineas.push(c + ": " + euros(g) + " de " + euros(limite[c]) + " (" + Math.round(g / limite[c] * 100) + " %)");
  }
  return lineas.join("\n");
}

const DIAS = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];

// Quita tildes y pasa a minúsculas: "Miércoles" -> "miercoles"
function limpiar(texto) {
  return String(texto).trim().toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
}

// Convierte "9:00", "09:00" o "9:00:00" en "09:00" (o null si no vale)
function leerHora(texto) {
  const r = /^(\d{1,2}):(\d{2})(:\d{2})?$/.exec(String(texto).trim());
  if (!r || Number(r[1]) > 23 || Number(r[2]) > 59) return null;
  return r[1].padStart(2, "0") + ":" + r[2];
}

// Convierte "15/12/2026" o "2026-12-15" en "2026-12-15" (o null si no vale)
function leerFecha(texto) {
  texto = String(texto).trim();
  let a, m, d;
  let r = /^(\d{1,2})\/(\d{1,2})\/(\d{2}|\d{4})$/.exec(texto);
  if (r) {
    d = Number(r[1]);
    m = Number(r[2]);
    a = Number(r[3]);
    if (a < 100) a += 2000;
  } else {
    r = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(texto);
    if (!r) return null;
    a = Number(r[1]);
    m = Number(r[2]);
    d = Number(r[3]);
  }
  const f = new Date(Date.UTC(a, m - 1, d));
  if (f.getUTCFullYear() !== a || f.getUTCMonth() !== m - 1 || f.getUTCDate() !== d) return null;
  return f.toISOString().slice(0, 10);
}

// Fecha de hoy en España, como texto: 2026-12-25
function hoyEnMadrid() {
  return Utilities.formatDate(new Date(), ZONA, "yyyy-MM-dd");
}

// Lee una pestaña tal como se ve en pantalla (null si no existe)
function leerPestana(libro, nombre) {
  const pestana = libro.getSheetByName(nombre);
  return pestana ? pestana.getDataRange().getDisplayValues() : null;
}

// Bloques del horario de un día, juntando las filas seguidas iguales
function bloquesHorario(libro, dia) {
  const valores = leerPestana(libro, "Horario");
  if (!valores) return ["Falta la pestaña Horario."];
  const titulos = valores[0].map(limpiar);
  const colInicio = titulos.indexOf("inicio");
  const colDia = titulos.indexOf(limpiar(dia));
  if (colInicio < 0 || colDia < 0) return ["Revisa los títulos de la pestaña Horario."];

  const filas = valores.slice(1)
    .map(v => ({ hora: leerHora(v[colInicio]), que: String(v[colDia]).trim() }))
    .filter(f => f.hora)
    .sort((x, y) => x.hora.localeCompare(y.hora));

  const lineas = [];
  let anterior = "";
  for (const f of filas) {
    const nocheInicial = f.hora === "00:00" && limpiar(f.que) === "dormir";
    if (f.que && f.que !== anterior && !nocheInicial) lineas.push(f.hora + " " + f.que);
    anterior = f.que;
  }
  return lineas;
}

// Rutina de deporte de un día
function lineasDeporte(libro, dia) {
  const valores = leerPestana(libro, "Deporte");
  if (!valores) return ["Deporte", "Falta la pestaña Deporte."];
  const fila = valores.slice(1).find(v => limpiar(v[0]) === limpiar(dia));
  if (!fila) return ["Deporte", "Nada apuntado para hoy."];
  const lineas = ["Deporte: " + fila[1]];
  if (String(fila[2] || "").trim()) lineas.push(String(fila[2]).trim());
  return lineas;
}

// Lee la pestaña Recordatorios. Devuelve los válidos y las filas que no se entienden
function leerRecordatorios(libro) {
  const valores = leerPestana(libro, "Recordatorios");
  const filas = [];
  const malas = [];
  if (!valores) return { filas: filas, malas: malas, falta: true };
  valores.slice(1).forEach((v, i) => {
    if (v.slice(0, 3).every(c => String(c).trim() === "")) return;
    const fecha = leerFecha(v[0]);
    const hora = String(v[1]).trim() === "" ? "" : leerHora(v[1]);
    const texto = String(v[2]).trim();
    if (!fecha || hora === null || !texto) {
      malas.push(i + 2);
      return;
    }
    filas.push({ fecha: fecha, hora: hora, texto: texto, fila: i + 2 });
  });
  return { filas: filas, malas: malas, falta: false };
}

// El mensaje del día
// soloDia: título con el día de la semana en vez del saludo
function textoParte(libro, hoy, soloDia) {
  const [a, m, d] = hoy.split("-").map(Number);
  const dia = DIAS[new Date(Date.UTC(a, m - 1, d)).getUTCDay()];
  const mes = MESES[m - 1][0].toUpperCase() + MESES[m - 1].slice(1);

  const titulo = soloDia ? dia[0].toUpperCase() + dia.slice(1) + " " + d + " de " + mes : "Buenos días" + (NOMBRE ? ", " + NOMBRE : "") + ", " + d + " de " + mes;
  const lineas = [titulo, "", "Horario"];
  lineas.push(...bloquesHorario(libro, dia));
  lineas.push("");
  lineas.push(...lineasDeporte(libro, dia));

  const rec = leerRecordatorios(libro);
  const deHoy = rec.filas.filter(f => f.fecha === hoy)
    .sort((x, y) => (x.hora || "99:99").localeCompare(y.hora || "99:99"));
  lineas.push("", "Recordatorios");
  if (rec.falta) lineas.push("Falta la pestaña Recordatorios.");
  else if (deHoy.length === 0) lineas.push("Ninguno");
  else lineas.push(...deHoy.map(f => (f.hora || "Durante el día:") + " " + f.texto));
  if (rec.malas.length > 0) {
    lineas.push("", "No he entendido las filas " + rec.malas.join(", ") + " de Recordatorios. Revisa fecha y hora.");
  }
  return lineas.join("\n");
}

// Lo que necesita el avisador: el parte y los recordatorios con hora de hoy y mañana
function datosAvisos(libro) {
  const hoy = hoyEnMadrid();
  const [a, m, d] = hoy.split("-").map(Number);
  const manana = new Date(Date.UTC(a, m - 1, d + 1)).toISOString().slice(0, 10);
  const recordatorios = leerRecordatorios(libro).filas
    .filter(f => f.hora && (f.fecha === hoy || f.fecha === manana));
  return { fecha: hoy, parte: textoParte(libro, hoy), recordatorios: recordatorios };
}

// "2026-12-25" -> "25/12/2026"
function fechaCorta(fecha) {
  return fecha.split("-").reverse().join("/");
}

// Escribe un recordatorio en la primera fila libre
function anadirRecordatorio(libro, datos) {
  const pestana = libro.getSheetByName("Recordatorios");
  if (!pestana) return "Falta la pestaña Recordatorios.";
  const fecha = leerFecha(datos.fecha);
  const hora = datos.hora ? leerHora(datos.hora) : "";
  const texto = String(datos.texto || "").trim();
  if (!fecha || hora === null || !texto) return "Datos no válidos.";
  // El apóstrofo guarda cada dato como texto, nunca como fórmula
  pestana.getRange(pestana.getLastRow() + 1, 1, 1, 3)
    .setValues([["'" + fechaCorta(fecha), hora ? "'" + hora : "", "'" + texto]]);
  return "OK";
}

// Recordatorios de hoy en adelante, ordenados. La lista y /quitar usan el mismo orden
function pendientesOrdenados(libro) {
  const hoy = hoyEnMadrid();
  return leerRecordatorios(libro).filas
    .filter(f => f.fecha >= hoy)
    .sort((x, y) => (x.fecha + (x.hora || "99:99")).localeCompare(y.fecha + (y.hora || "99:99")));
}

function describir(f) {
  return fechaCorta(f.fecha) + " " + (f.hora || "(sin hora)") + " " + f.texto;
}

function textoPendientes(libro) {
  const lista = pendientesOrdenados(libro);
  if (lista.length === 0) return "No tienes recordatorios pendientes.";
  return "Recordatorios pendientes\n" + lista.map((f, i) => (i + 1) + ". " + describir(f)).join("\n");
}

function quitarRecordatorio(libro, numero) {
  const f = pendientesOrdenados(libro)[numero - 1];
  if (!f) return "No hay ningún recordatorio con ese número. Mira /recordatorios.";
  libro.getSheetByName("Recordatorios").deleteRow(f.fila);
  return "Quitado: " + describir(f);
}

// Describe la última fila de Movimientos, sin borrarla
function textoUltimo(hoja) {
  const ultima = hoja.getLastRow();
  if (ultima < 2) return "No hay nada que borrar.";
  const fila = hoja.getRange(ultima, 1, 1, 5).getValues()[0];
  return "Último: " + fila[1] + " de " + euros(Number(fila[2])) + " (" + (fila[4] || fila[3]) + ")";
}

// ---------- Plan de estudio ----------

// Devuelve la pestaña; si no existe, la crea con sus títulos
function pestanaConTitulos(libro, nombre, titulos) {
  let pestana = libro.getSheetByName(nombre);
  if (!pestana) {
    pestana = libro.insertSheet(nombre);
    pestana.getRange(1, 1, 1, titulos.length).setValues([titulos]).setFontWeight("bold");
    pestana.setFrozenRows(1);
  }
  return pestana;
}

// Ratos de una actividad del Horario, por día: [["06:15", "08:00"], ...]
function huecosDe(libro, actividad) {
  const huecos = {};
  const valores = leerPestana(libro, "Horario");
  if (!valores) return huecos;
  const titulos = valores[0].map(limpiar);
  const colInicio = titulos.indexOf("inicio");
  if (colInicio < 0) return huecos;
  for (const dia of DIAS) {
    const colDia = titulos.indexOf(limpiar(dia));
    if (colDia < 0) continue;
    const filas = valores.slice(1)
      .map(v => ({ hora: leerHora(v[colInicio]), que: limpiar(v[colDia]) }))
      .filter(f => f.hora)
      .sort((x, y) => x.hora.localeCompare(y.hora));
    const bloques = [];
    let desde = null;
    for (const f of filas) {
      if (f.que === actividad && !desde) desde = f.hora;
      if (f.que !== actividad && desde) {
        bloques.push([desde, f.hora]);
        desde = null;
      }
    }
    if (desde) bloques.push([desde, "24:00"]);
    huecos[dia] = bloques;
  }
  return huecos;
}

function datosEstudio(libro) {
  const examenes = pestanaConTitulos(libro, "Exámenes", ["Asignatura", "Fecha", "Temas", "Dificultad (1-3)"]);
  const sesiones = pestanaConTitulos(libro, "Sesiones", ["Fecha", "Asignatura", "Tarea", "Hecho"]);
  const resultado = { huecos: huecosDe(libro, "estudio"), examenes: [], hechas: [], malas: [] };

  examenes.getDataRange().getDisplayValues().slice(1).forEach((v, i) => {
    if (v.slice(0, 4).every(c => String(c).trim() === "")) return;
    const asignatura = String(v[0]).trim();
    const fecha = leerFecha(v[1]);
    const temas = String(v[2]).trim();
    const dificultad = String(v[3]).trim() === "" ? 2 : Number(v[3]);
    if (!asignatura || !fecha || !temas || ![1, 2, 3].includes(dificultad)) {
      resultado.malas.push(i + 2);
      return;
    }
    resultado.examenes.push({ asignatura: asignatura, fecha: fecha, temas: temas, dificultad: dificultad });
  });

  sesiones.getDataRange().getDisplayValues().slice(1).forEach(v => {
    const fecha = leerFecha(v[0]);
    if (!fecha) return;
    resultado.hechas.push({ fecha: fecha, asignatura: String(v[1]).trim(), tarea: String(v[2]).trim(),
                            hecho: limpiar(v[3]) === "si" });
  });
  return resultado;
}

function apuntarEstudio(libro, datos) {
  const pestana = pestanaConTitulos(libro, "Sesiones", ["Fecha", "Asignatura", "Tarea", "Hecho"]);
  const fecha = leerFecha(datos.fecha);
  if (!fecha || !Array.isArray(datos.filas) || datos.filas.length === 0) return "Datos no válidos.";
  // El apóstrofo guarda cada dato como texto, nunca como fórmula
  const filas = datos.filas.map(f => ["'" + fechaCorta(fecha), "'" + String(f.asignatura),
                                      "'" + String(f.tarea), f.hecho ? "sí" : "no"]);
  pestana.getRange(pestana.getLastRow() + 1, 1, filas.length, 4).setValues(filas);
  return "OK";
}

// ---------- Predicción de fin de mes ----------

// Movimientos recientes, gastos e ingresos fijos y presupuestos
function datosPrediccion(hoja) {
  const libro = hoja.getParent();
  const hoy = hoyEnMadrid();
  const [a, m, d] = hoy.split("-").map(Number);
  const desde = new Date(Date.UTC(a, m - 1, d - 62)).toISOString().slice(0, 10);
  const resultado = { hoy: hoy, primera: "", movimientos: [], fijos: [], limites: limites(hoja), malas: [] };

  for (const fila of hoja.getDataRange().getValues().slice(1)) {
    if (!(fila[0] instanceof Date)) continue;
    const dia = Utilities.formatDate(fila[0], ZONA, "yyyy-MM-dd");
    const importe = Number(fila[2]);
    if (dia > hoy || isNaN(importe)) continue;
    if (!resultado.primera || dia < resultado.primera) resultado.primera = dia;
    if (dia >= desde) {
      resultado.movimientos.push({ fecha: dia, tipo: fila[1], importe: importe, categoria: String(fila[4] || "") });
    }
  }

  const fijos = pestanaConTitulos(libro, "Fijos", ["Concepto", "Tipo (Gasto o Ingreso)", "Importe"]);
  fijos.getDataRange().getValues().slice(1).forEach((v, i) => {
    if (v.slice(0, 3).every(c => String(c).trim() === "")) return;
    const tipo = limpiar(v[1]) === "gasto" ? "Gasto" : limpiar(v[1]) === "ingreso" ? "Ingreso" : "";
    const importe = typeof v[2] === "number" ? v[2] : Number(String(v[2]).replace("€", "").trim().replace(",", "."));
    if (!tipo || !(importe > 0)) {
      resultado.malas.push(i + 2);
      return;
    }
    resultado.fijos.push({ tipo: tipo, importe: importe });
  });
  return resultado;
}

// ---------- Entrenador ----------

// Rutina de hoy, a qué hora acaba el deporte y tu historial
function datosEntreno(libro) {
  const hoy = hoyEnMadrid();
  const [a, m, d] = hoy.split("-").map(Number);
  const dia = DIAS[new Date(Date.UTC(a, m - 1, d)).getUTCDay()];
  const rutinas = leerPestana(libro, "Deporte") || [];
  const fila = rutinas.slice(1).find(v => limpiar(v[0]) === limpiar(dia));
  const bloques = huecosDe(libro, "deporte")[dia] || [];
  const resultado = { rutina: fila ? String(fila[1]).trim() : "",
                      fin: bloques.length ? bloques[bloques.length - 1][1] : "", historial: [] };
  pestanaConTitulos(libro, "Entrenos", ["Fecha", "Rutina", "Resultado"])
    .getDataRange().getDisplayValues().slice(1).forEach(v => {
      const fecha = leerFecha(v[0]);
      if (fecha) resultado.historial.push({ fecha: fecha, rutina: String(v[1]).trim(), resultado: String(v[2]).trim() });
    });
  return resultado;
}

function apuntarEntreno(libro, datos) {
  const pestana = pestanaConTitulos(libro, "Entrenos", ["Fecha", "Rutina", "Resultado"]);
  const fecha = leerFecha(datos.fecha);
  if (!fecha || !datos.rutina || !datos.resultado) return "Datos no válidos.";
  pestana.getRange(pestana.getLastRow() + 1, 1, 1, 3)
    .setValues([["'" + fechaCorta(fecha), "'" + String(datos.rutina), "'" + String(datos.resultado)]]);
  return "OK";
}

// ---------- Puesta en marcha (se ejecuta una sola vez, a mano) ----------

// Crea una pestaña con ejemplos, solo si no existe
function crearPestana(libro, nombre, filas) {
  if (libro.getSheetByName(nombre)) return;
  const pestana = libro.insertSheet(nombre);
  const rango = pestana.getRange(1, 1, filas.length, filas[0].length);
  if (nombre === "Horario") rango.setNumberFormat("@");  // las horas, como texto
  rango.setValues(filas);
  pestana.getRange(1, 1, 1, filas[0].length).setFontWeight("bold");
  pestana.setFrozenRows(1);
}

function preparar() {
  const libro = SpreadsheetApp.getActiveSpreadsheet();
  libro.setSpreadsheetLocale("es_ES");
  libro.setSpreadsheetTimeZone(ZONA);

  crearPestana(libro, "Movimientos", [["Fecha", "Tipo", "Importe", "Concepto", "Categoría"]]);
  crearPestana(libro, "Presupuestos", [["Categoría", "Límite mensual"], ["comida", 150], ["ocio", 60]]);
  const semana = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"];
  const bloque = (hora, laborable, finde) => [hora].concat(Array(5).fill(laborable), Array(2).fill(finde));
  crearPestana(libro, "Horario", [["Inicio"].concat(semana),
    bloque("07:00", "Desayuno", "Libre"), bloque("08:00", "Estudio", "Libre"),
    bloque("10:00", "Clases", "Libre"), bloque("14:00", "Comida", "Comida"),
    bloque("15:00", "Libre", "Libre"), bloque("18:00", "Deporte", "Libre"),
    bloque("19:00", "Libre", "Libre"), bloque("23:00", "Dormir", "Dormir")]);
  crearPestana(libro, "Deporte", [["Día", "Rutina", "Detalle"],
    ["Lunes", "Fuerza", "3 vueltas: sentadillas 10, flexiones 8, plancha 30 s"],
    ["Martes", "Carrera suave", "20 minutos a ritmo de poder hablar"],
    ["Miércoles", "Fuerza", "3 vueltas: sentadillas 10, flexiones 8, plancha 30 s"],
    ["Jueves", "Intervalos", "6 x 200 m rápido y 200 m andando"],
    ["Viernes", "Fuerza", "3 vueltas: sentadillas 10, flexiones 8, plancha 30 s"],
    ["Sábado", "Descanso", ""], ["Domingo", "Descanso", ""]]);
  crearPestana(libro, "Recordatorios", [["Fecha", "Hora", "Texto"]]);
  crearPestana(libro, "Exámenes", [["Asignatura", "Fecha", "Temas", "Dificultad (1-3)"]]);
  crearPestana(libro, "Sesiones", [["Fecha", "Asignatura", "Tarea", "Hecho"]]);
  crearPestana(libro, "Entrenos", [["Fecha", "Rutina", "Resultado"]]);
  crearPestana(libro, "Fijos", [["Concepto", "Tipo (Gasto o Ingreso)", "Importe"]]);

  // La clave que protege tu hoja se crea sola
  const propiedades = PropertiesService.getScriptProperties();
  if (!propiedades.getProperty("CLAVE")) {
    propiedades.setProperty("CLAVE", Utilities.getUuid() + Utilities.getUuid());
  }
  Logger.log("Tu clave (cópiala y no la compartas): " + propiedades.getProperty("CLAVE"));
}
