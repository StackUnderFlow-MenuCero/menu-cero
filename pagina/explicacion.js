// El voraz paso a paso en el simulador (paso 5, «Resultados»).
//
// Muestra en cuatro pasos cómo armó el voraz el menú de un día: prioridades, kg en
// riesgo, puntajes y el llenado decisión por decisión. No calcula nada: dibuja lo
// que devuelve src/menucero/explicacion.py (acción «explicar» de
// scripts/simulador_web.py), que repite el voraz real con el inventario de ese día.
//
// Uso: MenuCeroExplicacion.montar(raiz, datos, { fechas, cargar }) donde datos es la
// explicación de un día y cargar(dia) devuelve la de otro día (o null si falla).

(function () {
  "use strict";

  const EPS = 1e-9;
  const PASOS = [
    { id: "prioridades", titulo: "Prioridades" },
    { id: "riesgo", titulo: "Kg en riesgo" },
    { id: "puntajes", titulo: "Puntajes" },
    { id: "menu", titulo: "Menú del día" },
  ];
  const PASADA = {
    fijo: { n: 1, titulo: "Pasada 1 · platillos de la carta fija" },
    secundaria: { n: 2, titulo: "Pasada 2 · platillos solo del menú del día" },
  };
  const TIPO = { fijo: "Carta fija", secundaria: "Solo menú del día" };
  const MS_TURNO = 1800;

  const fmt = (x, d = 2) =>
    Number(x).toLocaleString("es-MX", { minimumFractionDigits: d, maximumFractionDigits: d });
  const kg = (x) => `${fmt(x)} kg`;
  const pesos = (x) => "$" + Number(x).toLocaleString("es-MX", { maximumFractionDigits: 0 });
  const escapar = (s) =>
    String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const icono = (n) => (window.MenuCeroSitio ? window.MenuCeroSitio.icono(n) : "");
  const pct = (x, max) => (max > EPS ? Math.max(0, Math.min(100, (100 * x) / max)) : 0);

  function vence(d) {
    if (d < 0) return d === -1 ? "caducó ayer" : `caducó hace ${-d} días`;
    if (d === 0) return "vence hoy";
    if (d === 1) return "vence mañana";
    return `vence en ${d} días`;
  }

  // Agrupa los eventos del voraz en turnos: un turno es un ingrediente de la lista L
  // atendido en una pasada, con las recetas que probó.
  function turnosDe(eventos) {
    const turnos = [];
    for (const ev of eventos) {
      if (ev.tipo === "pasada") {
        if (!ev.hay) turnos.push({ tipo: "pasada_vacia", pasada: ev.pasada, intentos: [], suma: 0 });
        continue;
      }
      const ultimo = turnos[turnos.length - 1];
      if (
        ev.tipo === "decision" &&
        ultimo &&
        ultimo.tipo === "decision" &&
        ultimo.pasada === ev.pasada &&
        ultimo.ingrediente === ev.ingrediente
      ) {
        ultimo.intentos.push(ev);
        ultimo.suma += ev.porciones;
        continue;
      }
      turnos.push({
        tipo: ev.tipo,
        pasada: ev.pasada,
        ingrediente: ev.ingrediente,
        pendiente: ev.pendiente,
        intentos: ev.tipo === "decision" ? [ev] : [],
        suma: ev.tipo === "decision" ? ev.porciones : 0,
      });
    }
    return turnos;
  }

  function montar(raiz, datosIniciales, opciones = {}) {
    let datos = datosIniciales;
    let paso = 0;
    let reloj = null;
    let soloConPorciones = true;
    let posicion = 0; // paso 4: 0 = antes de empezar; k = después del turno k

    // --- datos derivados del día ---------------------------------------------------

    let ING, REC, turnos;
    function preparar() {
      ING = Object.fromEntries(datos.ingredientes.map((f) => [f.id, f]));
      REC = Object.fromEntries(datos.recetas.map((r) => [r.id, r]));
      turnos = turnosDe(datos.eventos);
    }
    preparar();

    const nombreIng = (id) => (ING[id] ? ING[id].nombre : datos.nombres[id] || id);
    const nombreRec = (id) => (REC[id] ? REC[id].platillo : id);
    const visibles = () => turnos.filter((t) => !soloConPorciones || t.suma > 0 || t.tipo === "pasada_vacia");

    // --- armazón ---------------------------------------------------------------------

    raiz.innerHTML = `
      <div class="explica-cabeza">
        <label class="campo explica-dia">
          <span>Día que se explica</span>
          <select></select>
        </label>
        <ol class="explica-pasos" aria-label="Pasos del voraz">
          ${PASOS.map(
            (p, k) => `<li><button type="button" data-paso="${k}">
              <span class="explica-num">${k + 1}</span><span>${p.titulo}</span></button></li>`,
          ).join("")}
        </ol>
      </div>
      <div class="explica-cuerpo" tabindex="-1"></div>
      <div class="explica-nav">
        <button type="button" class="boton secundario" data-mover="-1" data-icono="arrow-left">Paso anterior</button>
        <button type="button" class="boton" data-mover="1" data-icono="arrow-right" data-icono-lado="fin">Paso siguiente</button>
      </div>`;
    if (window.MenuCeroSitio) window.MenuCeroSitio.dibujarIconos(raiz);

    const $ = (sel) => raiz.querySelector(sel);
    const cuerpo = $(".explica-cuerpo");
    const selDia = $(".explica-dia select");

    (opciones.fechas || [datos.fecha_corta]).forEach((f, k) => {
      selDia.insertAdjacentHTML("beforeend", `<option value="${k + 1}">Día ${k + 1} · ${escapar(f)}</option>`);
    });
    selDia.value = String(datos.dia || 1);
    selDia.addEventListener("change", () => {
      const nuevo = opciones.cargar ? opciones.cargar(Number(selDia.value)) : null;
      if (!nuevo) {
        selDia.value = String(datos.dia);
        return;
      }
      detener();
      datos = nuevo;
      preparar();
      posicion = 0;
      pintar();
    });

    raiz.querySelector(".explica-pasos").addEventListener("click", (e) => {
      const b = e.target.closest("[data-paso]");
      if (b) irAPaso(Number(b.dataset.paso));
    });
    raiz.querySelector(".explica-nav").addEventListener("click", (e) => {
      const b = e.target.closest("[data-mover]");
      if (b) irAPaso(paso + Number(b.dataset.mover));
    });

    function irAPaso(k) {
      if (k < 0 || k >= PASOS.length || k === paso) return;
      detener();
      paso = k;
      pintar();
      raiz.scrollIntoView({ block: "start", behavior: "smooth" });
      cuerpo.focus({ preventScroll: true });
    }

    // Las barras arrancan en 0 y crecen hasta su valor: así se anima cada paso.
    function animarBarras() {
      const barras = cuerpo.querySelectorAll("[data-ancho]");
      requestAnimationFrame(() =>
        requestAnimationFrame(() => barras.forEach((b) => (b.style.width = b.dataset.ancho + "%"))),
      );
    }

    function pintar() {
      raiz.querySelectorAll(".explica-pasos button").forEach((b, k) => {
        if (k === paso) b.setAttribute("aria-current", "step");
        else b.removeAttribute("aria-current");
        b.classList.toggle("hecho", k < paso);
      });
      $('[data-mover="-1"]').disabled = paso === 0;
      const sig = $('[data-mover="1"]');
      sig.hidden = paso === PASOS.length - 1;
      if (!sig.hidden) {
        sig.firstChild.textContent = `Siguiente: ${PASOS[paso + 1].titulo}`;
      }
      cuerpo.innerHTML = [pasoPrioridades, pasoRiesgo, pasoPuntajes, pasoMenu][paso]();
      cuerpo.classList.remove("entrando");
      void cuerpo.offsetWidth; // reinicia la animación de entrada
      cuerpo.classList.add("entrando");
      if (window.MenuCeroSitio) window.MenuCeroSitio.dibujarIconos(cuerpo);
      if (paso === 3) montarMenu();
      animarBarras();
    }

    function encabezado(n, titulo, formula, texto) {
      return `
        <div class="explica-intro">
          <p class="explica-etiqueta">Paso ${n} de 4 · ${escapar(datos.fecha_corta)}</p>
          <h4>${titulo}</h4>
          <p class="explica-formula">${formula}</p>
          <p>${texto}</p>
        </div>`;
    }

    // --- paso 1: prioridades ---------------------------------------------------------

    function pasoPrioridades() {
      const vigentes = datos.por_prioridad.map((id) => ING[id]).filter((f) => f.kg > EPS);
      const fuera = datos.ingredientes.filter((f) => f.caducado || f.kg <= EPS);
      const filas = vigentes
        .map(
          (f, k) => `
          <li style="--i:${k}">
            <span class="explica-nombre">${escapar(f.nombre)}</span>
            <span class="explica-dato">${vence(f.dias)} · d = ${f.dias}</span>
            <span class="explica-barra"><span class="p" data-ancho="${pct(f.p, 1)}"></span></span>
            <span class="explica-cifra">1 / (${f.dias} + 1) = <strong>${fmt(f.p)}</strong></span>
          </li>`,
        )
        .join("");
      const notas = fuera.length
        ? `<p class="explica-nota">No entran: ${fuera
            .map((f) => `${escapar(f.nombre)} (${f.caducado ? vence(f.dias) : "sin existencia"})`)
            .join(", ")}.</p>`
        : "";
      return `
        ${encabezado(
          1,
          "Sacar la prioridad de cada ingrediente",
          "p = 1 / (d + 1), donde d son los días que faltan para que caduque",
          "Lo que vence hoy vale 1, lo de mañana 0.5, lo de dentro de una semana 0.125. Así el voraz atiende " +
            "primero lo que está por perderse. Lo que ya caducó no tiene prioridad: ya es merma.",
        )}
        ${vigentes.length ? `<ol class="explica-lista">${filas}</ol>` : '<p class="explica-vacio">No hay ingredientes con existencia este día.</p>'}
        ${notas}`;
    }

    // --- paso 2: kg en riesgo --------------------------------------------------------

    function pasoRiesgo() {
      const vigentes = datos.por_prioridad.map((id) => ING[id]).filter((f) => f.kg > EPS);
      const maximo = Math.max(EPS, ...vigentes.map((f) => f.kg));
      const filas = vigentes
        .map((f, k) => {
          const cuenta =
            f.reserva > EPS
              ? `${fmt(f.kg)} − ${fmt(f.reserva)} × ${f.dias + 1} = <strong>${kg(f.riesgo)}</strong>`
              : `La carta fija no lo usa: <strong>${kg(f.riesgo)}</strong>`;
          return `
          <li style="--i:${k}" class="${f.riesgo > EPS ? "" : "sin-riesgo"}">
            <span class="explica-nombre">${escapar(f.nombre)}</span>
            <span class="explica-dato">${kg(f.kg)} · ${vence(f.dias)}</span>
            <span class="explica-barra apilada">
              <span class="reservado" data-ancho="${pct(f.reservado, maximo)}"></span>
              <span class="riesgo" data-ancho="${pct(f.riesgo, maximo)}"></span>
            </span>
            <span class="explica-cifra">${cuenta}</span>
          </li>`;
        })
        .join("");
      const lista = datos.orden
        .map(
          (id, k) => `
          <li style="--i:${k}">
            <span class="explica-orden">${k + 1}</span>
            <span><strong>${escapar(nombreIng(id))}</strong>
            <small>p ${fmt(ING[id].p)} · ${kg(ING[id].riesgo)} · ${pesos(ING[id].valor_riesgo)}</small></span>
          </li>`,
        )
        .join("");
      return `
        ${encabezado(
          2,
          "Calcular cuántos kg están en riesgo",
          "en riesgo = máx(0, existencia − reserva diaria × (d + 1))",
          "La reserva diaria es lo que gasta la carta fija cada día (demanda fija × kg por porción). Lo que " +
            "la carta fija alcanza a usar antes de que caduque está a salvo; lo demás se perdería si nadie lo usa.",
        )}
        <p class="explica-leyenda">
          <span><i class="muestra reservado"></i>Lo usa la carta fija antes de caducar</span>
          <span><i class="muestra riesgo"></i>En riesgo: se pierde si no sale en el menú del día</span>
        </p>
        ${vigentes.length ? `<ol class="explica-lista">${filas}</ol>` : '<p class="explica-vacio">No hay ingredientes con existencia este día.</p>'}
        <h5 class="explica-sub">La lista L: el orden en que el voraz va a atender los ingredientes</h5>
        <p class="explica-nota">Solo entran los que tienen algo en riesgo. Van de mayor a menor prioridad y, si empatan, primero el que más dinero tiene en riesgo.</p>
        ${
          datos.orden.length
            ? `<ol class="explica-fichas">${lista}</ol>`
            : '<p class="explica-vacio">Nada está en riesgo este día: la carta fija alcanza a usarlo todo, y el menú del día queda vacío.</p>'
        }`;
    }

    // --- paso 3: puntajes ----------------------------------------------------------------

    function pasoPuntajes() {
      const recetas = [...datos.recetas].sort((a, b) => {
        const va = a.viable ? (a.puntaje > EPS ? 0 : 1) : 2;
        const vb = b.viable ? (b.puntaje > EPS ? 0 : 1) : 2;
        return va - vb || (b.puntaje || 0) - (a.puntaje || 0) || a.id.localeCompare(b.id);
      });
      const maximo = Math.max(EPS, ...recetas.map((r) => r.puntaje || 0));
      const tarjetas = recetas
        .map((r, k) => {
          const enRiesgo = r.ingredientes.filter((h) => h.en_riesgo);
          let cuerpoTarjeta;
          if (!r.viable) {
            cuerpoTarjeta = `<p class="explica-motivo">${escapar(r.motivo)}</p>`;
          } else if (r.puntaje <= EPS) {
            cuerpoTarjeta = '<p class="explica-motivo">No usa nada en riesgo: el voraz no la propone.</p>';
          } else {
            cuerpoTarjeta = `
              <span class="explica-barra"><span class="puntaje" data-ancho="${pct(r.puntaje, maximo)}"></span></span>
              <p class="explica-suma">${enRiesgo
                .map((h) => `<span>${escapar(nombreIng(h.id))} ${fmt(h.p)} × ${fmt(h.kg, 3)}</span>`)
                .join('<span class="op">+</span>')}<span class="op">=</span><strong>${fmt(r.puntaje, 3)}</strong></p>`;
          }
          const clase = !r.viable ? "fuera" : r.puntaje <= EPS ? "cero" : "";
          return `
            <li class="explica-receta ${clase}" style="--i:${k}">
              <div class="explica-receta-cabeza">
                <strong>${escapar(r.platillo)}</strong>
                <span class="explica-tipo ${r.tipo}">${TIPO[r.tipo]}</span>
              </div>
              ${cuerpoTarjeta}
            </li>`;
        })
        .join("");
      return `
        ${encabezado(
          3,
          "Darle un puntaje a cada platillo",
          "puntaje = Σ prioridad × kg por porción, solo de los ingredientes en riesgo",
          "Un platillo vale más mientras más kg por porción use de lo que está por perderse, y más si eso vence " +
            "pronto. Solo cuentan los que se piden como menú del día y alcanzan para al menos una porción con lo " +
            "que queda después de apartar lo de la carta fija de hoy.",
        )}
        <ol class="explica-recetas">${tarjetas}</ol>`;
    }

    // --- paso 4: el menú decisión por decisión ----------------------------------------

    function pasoMenu() {
      const lista = datos.orden
        .map(
          (id, k) => `
          <li data-ing="${escapar(id)}">
            <span class="explica-orden">${k + 1}</span>
            <span class="explica-nombre">${escapar(nombreIng(id))}</span>
            <span class="explica-barra"><span class="rescatado" style="width:0%"></span></span>
            <span class="explica-cifra"></span>
          </li>`,
        )
        .join("");
      return `
        ${encabezado(
          4,
          "Armar el menú del día con los ingredientes en riesgo",
          "porciones = mín(demanda que falta, lo que alcanza el inventario, las necesarias para rescatar lo pendiente)",
          "El voraz recorre la lista L dos veces: primero con los platillos de la carta fija y luego con los que " +
            "solo salen como menú del día. Para cada ingrediente prueba sus platillos de mayor a menor puntaje y " +
            "le asigna las porciones que puede, hasta rescatar todo lo que está en riesgo. Nunca se arrepiente de " +
            "una decisión: por eso es voraz.",
        )}
        <div class="explica-controles">
          <div class="visor-pasos">
            <button type="button" data-ir="inicio" aria-label="Al inicio" data-icono="rotate-ccw"></button>
            <button type="button" data-ir="-1" aria-label="Turno anterior" data-icono="arrow-left"></button>
            <button type="button" class="boton-chico" data-ir="reproducir" data-icono="play">Reproducir</button>
            <button type="button" data-ir="1" aria-label="Turno siguiente" data-icono="arrow-right"></button>
          </div>
          <p class="explica-contador" aria-live="polite"></p>
          <label class="campo-casilla">
            <input type="checkbox" class="explica-filtro" ${soloConPorciones ? "checked" : ""}>
            <span>Solo los turnos que agregan porciones</span>
          </label>
        </div>
        <div class="explica-turno" aria-live="polite"></div>
        <div class="explica-dos">
          <div class="tarjeta">
            <h5>Lista L · kg rescatados de lo que está en riesgo</h5>
            ${lista ? `<ol class="explica-lista explica-l">${lista}</ol>` : '<p class="explica-vacio">Nada en riesgo.</p>'}
          </div>
          <div class="tarjeta">
            <h5>Menú del día que se va armando</h5>
            <ul class="explica-menu"></ul>
            <p class="explica-total"></p>
          </div>
        </div>
        <div class="explica-final" hidden></div>`;
    }

    function estadoHasta(k, lista) {
      const pendiente = Object.fromEntries(datos.orden.map((id) => [id, ING[id].riesgo]));
      const porciones = {};
      const orden = [];
      for (const t of lista.slice(0, k)) {
        for (const ev of t.intentos) {
          if (!ev.porciones) continue;
          if (!(ev.receta in porciones)) orden.push(ev.receta);
          porciones[ev.receta] = ev.total;
          for (const c of ev.cambios) if (c.pendiente !== null) pendiente[c.id] = c.pendiente;
        }
      }
      return { pendiente, porciones, orden };
    }

    function montarMenu() {
      const controles = cuerpo.querySelector(".explica-controles");
      controles.addEventListener("click", (e) => {
        const b = e.target.closest("[data-ir]");
        if (!b) return;
        const n = visibles().length;
        if (b.dataset.ir === "reproducir") return reloj ? detener() : reproducir();
        detener();
        if (b.dataset.ir === "inicio") posicion = 0;
        else posicion = Math.max(0, Math.min(n, posicion + Number(b.dataset.ir)));
        pintarTurno();
      });
      cuerpo.querySelector(".explica-filtro").addEventListener("change", (e) => {
        // Conserva el punto de la corrida: el turno visible que corresponde al actual.
        const antes = visibles();
        const alFinal = posicion >= antes.length;
        const ultimo = antes[posicion - 1];
        soloConPorciones = e.target.checked;
        const ahora = visibles();
        if (alFinal) posicion = ahora.length;
        else posicion = ultimo ? ahora.filter((t) => turnos.indexOf(t) <= turnos.indexOf(ultimo)).length : 0;
        pintarTurno();
      });
      posicion = Math.min(posicion, visibles().length);
      pintarTurno();
    }

    function reproducir() {
      const lista = visibles();
      if (posicion >= lista.length) posicion = 0;
      const b = cuerpo.querySelector('[data-ir="reproducir"]');
      b.innerHTML = icono("pause") + "Pausa";
      b.setAttribute("aria-pressed", "true");
      const avanzar = () => {
        if (posicion >= visibles().length) return detener();
        posicion += 1;
        pintarTurno();
        reloj = setTimeout(avanzar, MS_TURNO);
      };
      avanzar();
    }

    function detener() {
      clearTimeout(reloj);
      reloj = null;
      const b = cuerpo.querySelector('[data-ir="reproducir"]');
      if (b) {
        b.innerHTML = icono("play") + "Reproducir";
        b.setAttribute("aria-pressed", "false");
      }
    }

    function textoIntento(ev) {
      const r = REC[ev.receta];
      const termino = (clave, n, texto) =>
        `<span class="${ev.decide === clave ? "decide" : ""}">${n} ${texto}</span>`;
      let resultado;
      if (ev.porciones > 0) {
        resultado = `<strong class="suma">${ev.porciones} ${ev.porciones === 1 ? "porción" : "porciones"}</strong>`;
      } else if (ev.decide === "demanda") {
        resultado = '<strong class="nada">0</strong>: ya tiene todas las porciones que se venden en el día';
      } else {
        resultado = `<strong class="nada">0</strong>: no alcanza ${escapar(nombreIng(ev.limita))}`;
      }
      const cuenta =
        ev.decide === "demanda" && ev.porciones === 0
          ? ""
          : `mín(${termino("demanda", ev.tope_demanda, "que faltan por vender")}, ${termino(
              "inventario",
              ev.tope_stock,
              `que alcanzan (limita ${escapar(nombreIng(ev.limita))})`,
            )}, ${termino("rescate", ev.necesarias, "para rescatar lo pendiente")}) = `;
      return `<li><span class="explica-intento-receta"><strong>${escapar(r.platillo)}</strong>
        <small>puntaje ${fmt(r.puntaje, 3)}</small></span>
        <span class="explica-intento-cuenta">${cuenta}${resultado}</span></li>`;
    }

    function textoTurno(t) {
      if (!t) {
        return `<p class="explica-etiqueta">Antes de empezar</p>
          <p>Todo lo que está en riesgo sigue pendiente y el menú del día está vacío. Pulsa «Reproducir» o
          avanza turno por turno.</p>`;
      }
      const pasada = PASADA[t.pasada];
      if (t.tipo === "pasada_vacia") {
        return `<p class="explica-etiqueta">${pasada.titulo}</p>
          <p>No hay ${t.pasada === "fijo" ? "platillos de la carta fija" : "platillos de solo menú del día"} que se
          puedan preparar y usen algo en riesgo: esta pasada no agrega nada.</p>`;
      }
      const f = ING[t.ingrediente];
      const lugar = datos.orden.indexOf(t.ingrediente) + 1;
      const cabeza = `<p class="explica-etiqueta">${pasada.titulo}</p>
        <p>Atiende a <strong>${escapar(f.nombre)}</strong> (n.º ${lugar} de la lista L, prioridad ${fmt(f.p)}):
        faltan <strong>${kg(t.pendiente)}</strong> por rescatar.</p>`;
      if (t.tipo === "rescatado") {
        return cabeza + "<p>Ya quedó rescatado con lo que se asignó antes: pasa al siguiente.</p>";
      }
      if (t.tipo === "sin_candidatas") {
        return cabeza + "<p>Ningún platillo de esta pasada que se pueda preparar lo usa: pasa al siguiente.</p>";
      }
      const ultimo = t.intentos[t.intentos.length - 1];
      const cierre =
        ultimo.despues <= EPS
          ? `<p class="explica-cierre">${escapar(f.nombre)} quedó rescatado: no prueba más platillos.</p>`
          : `<p class="explica-cierre">Quedan ${kg(ultimo.despues)} de ${escapar(f.nombre)} sin rescatar en esta pasada.</p>`;
      return `${cabeza}<ol class="explica-intentos">${t.intentos.map(textoIntento).join("")}</ol>${cierre}`;
    }

    function pintarTurno() {
      const lista = visibles();
      const n = lista.length;
      posicion = Math.min(posicion, n);
      const t = posicion > 0 ? lista[posicion - 1] : null;
      const e = estadoHasta(posicion, lista);

      cuerpo.querySelector(".explica-contador").textContent = n
        ? posicion === 0
          ? `Inicio · ${n} turnos`
          : `Turno ${posicion} de ${n}`
        : "Sin turnos";
      cuerpo.querySelector('[data-ir="-1"]').disabled = posicion === 0;
      cuerpo.querySelector('[data-ir="inicio"]').disabled = posicion === 0;
      cuerpo.querySelector('[data-ir="1"]').disabled = posicion >= n;

      const caja = cuerpo.querySelector(".explica-turno");
      caja.innerHTML = textoTurno(t);
      caja.classList.remove("entrando");
      void caja.offsetWidth;
      caja.classList.add("entrando");

      for (const li of cuerpo.querySelectorAll(".explica-l li")) {
        const id = li.dataset.ing;
        const riesgo = ING[id].riesgo;
        const rescatado = Math.max(0, riesgo - e.pendiente[id]);
        li.querySelector(".rescatado").style.width = pct(rescatado, riesgo) + "%";
        li.querySelector(".explica-cifra").textContent = `${fmt(rescatado)} de ${kg(riesgo)}`;
        li.classList.toggle("actual", !!t && t.ingrediente === id);
        li.classList.toggle("completo", rescatado >= riesgo - 1e-6);
      }

      const menu = cuerpo.querySelector(".explica-menu");
      const sumo = {};
      for (const ev of t ? t.intentos : []) if (ev.porciones) sumo[ev.receta] = (sumo[ev.receta] || 0) + ev.porciones;
      menu.innerHTML = e.orden.length
        ? e.orden
            .map(
              (id) => `<li class="${sumo[id] ? "nuevo" : ""}">
                <span>${escapar(nombreRec(id))} <small>${TIPO[REC[id].tipo]}</small></span>
                <span>${sumo[id] ? `<small class="mas">+${sumo[id]}</small>` : ""}<strong>${e.porciones[id]}</strong></span></li>`,
            )
            .join("")
        : '<li class="explica-vacio">Todavía no hay platillos.</li>';
      const total = Object.values(e.porciones).reduce((a, b) => a + b, 0);
      cuerpo.querySelector(".explica-total").textContent = e.orden.length
        ? `${e.orden.length} ${e.orden.length === 1 ? "platillo" : "platillos"} · ${total} porciones`
        : "";

      const final = cuerpo.querySelector(".explica-final");
      final.hidden = posicion < n && n > 0;
      if (!final.hidden) final.innerHTML = resumen(e);
    }

    function resumen(e) {
      const rescatado = datos.orden.reduce((s, id) => s + Math.max(0, ING[id].riesgo - e.pendiente[id]), 0);
      const quedan = datos.riesgo_total - rescatado;
      const platillos = Object.keys(datos.porciones).length;
      const porciones = Object.values(datos.porciones).reduce((a, b) => a + b, 0);
      const coincide = datos.coincide
        ? `<p class="explica-coincide">${icono("check")}Es el mismo menú que aparece en el día ${datos.dia} del
           escenario B en los resultados de arriba.</p>`
        : "";
      if (!platillos) {
        return `<h5>Resultado: menú del día vacío</h5>
          <p>${
            datos.orden.length
              ? "Hay ingredientes en riesgo, pero ningún platillo que los use alcanza para una porción con lo que queda."
              : "No hay nada en riesgo: la carta fija alcanza a usarlo todo."
          }</p>${coincide}`;
      }
      return `<h5>Resultado: ${platillos} ${platillos === 1 ? "platillo" : "platillos"} y ${porciones} porciones</h5>
        <p>Rescata <strong>${kg(rescatado)}</strong> de los ${kg(datos.riesgo_total)} en riesgo${
          quedan > 0.005 ? `; ${kg(quedan)} no los pudo usar ningún platillo` : ""
        }. Su valor es <strong>V = Σ prioridad × kg rescatado = ${fmt(datos.valor, 3)}</strong>, el número que el
        voraz trata de hacer lo más grande posible.</p>${coincide}`;
    }

    pintar();

    return {
      destruir() {
        detener();
        raiz.innerHTML = "";
      },
    };
  }

  window.MenuCeroExplicacion = { montar };
})();
