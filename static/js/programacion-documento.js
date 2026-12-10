{
    const documento = document.querySelector("[data-documento-programacion]");
    const grupo = documento.elements.grupo;
    const rama = documento.elements.rama;
    const logo = documento.querySelector("[data-logo-grupo]");
    const avisoLogo = documento.querySelector("[data-logo-vacio]");
    const nombreGrupo = documento.querySelector("[data-nombre-grupo]");
    const inicio = documento.elements.fecha_hora;
    const asistentes = documento.elements.responsables_asistentes;
    const dias = documento.querySelector("[data-dias]");
    const datosDias = documento.elements.dias_adicionales;
    const plantillaDia = documento.querySelector("[data-plantilla-dia]");
    const plantillaActividad = documento.querySelector("[data-plantilla-actividad]");
    const total = documento.querySelector('input[name$="-TOTAL_FORMS"]');
    const maximo = documento.querySelector('input[name$="-MAX_NUM_FORMS"]');
    const urlCatalogo = documento.dataset.urlCatalogo;
    const busquedas = new WeakMap();

    function actualizarGrupo() {
        const opcion = grupo.selectedOptions[0];
        const nombre = grupo.value ? opcion.textContent.trim() : "";
        const rutaLogo = opcion?.dataset.logo;
        nombreGrupo.textContent = nombre || "Grupo scout";
        logo.hidden = !rutaLogo;
        avisoLogo.hidden = Boolean(rutaLogo);
        if (rutaLogo) {
            logo.src = rutaLogo;
            logo.alt = `Logo de ${nombre}`;
        } else {
            logo.removeAttribute("src");
            logo.alt = "";
        }
    }

    function actualizarRama() {
        const color = rama.selectedOptions[0]?.dataset.color;
        if (color) {
            documento.style.setProperty("--documento-rama", color);
        } else {
            documento.style.removeProperty("--documento-rama");
        }
    }

    function nombresAsistentes() {
        const nombres = new Map();
        for (const linea of asistentes.value.split(/\r?\n/)) {
            const nombre = linea.trim();
            if (nombre && !nombres.has(nombre.toLowerCase())) {
                nombres.set(nombre.toLowerCase(), nombre);
            }
        }
        return [...nombres.values()];
    }

    function actualizarEncargado(selector, nombres) {
        const elegido = selector.value;
        const anterior = selector.dataset.encargadoAnterior;
        const opciones = [new Option("Sin asignar", ""), ...nombres.map(nombre => new Option(nombre, nombre))];
        if (anterior && !nombres.includes(anterior)) {
            opciones.push(new Option(`${anterior} (asignación anterior)`, anterior));
        }
        if (elegido && elegido !== anterior && !nombres.includes(elegido)) {
            opciones.push(new Option(`${elegido} (fuera de la lista)`, elegido));
        }
        selector.replaceChildren(...opciones);
        selector.value = elegido;
    }

    function duracionEnMilisegundos(valor) {
        const texto = valor.trim().replaceAll(",", ".");
        // Formatos que admite DurationField de Django.
        const normal = /^(?:(?<dias>-?\d+) (?:days?, )?)?(?<signo>-?)(?:(?:(?<horas>\d+):)?(?<minutos>\d+):)?(?<segundos>\d+(?:\.\d{1,12})?)$/;
        const intervalo = /^(?:(?<dias>-?\d+) days? ?)?(?:(?<signo>[-+]?)?(?<horas>\d+):(?<minutos>\d{2}):(?<segundos>\d{2}(?:\.\d{1,6})?))?$/;
        const iso = /^(?<signo>[-+]?)P(?:(?<dias>\d+(?:\.\d+)?)D)?(?:T(?:(?<horas>\d+(?:\.\d+)?)H)?(?:(?<minutos>\d+(?:\.\d+)?)M)?(?:(?<segundos>\d+(?:\.\d+)?)S)?)?$/;
        const formatoIso = texto.match(iso);
        const partes = (formatoIso || texto.match(normal) || (texto && texto.match(intervalo)))?.groups;
        if (!partes) {
            return NaN;
        }

        const signo = partes.signo === "-" ? -1 : 1;
        const dias = Number(partes.dias || 0) * (formatoIso ? signo : 1);
        const segundos = Number(partes.horas || 0) * 3600
            + Number(partes.minutos || 0) * 60
            + Number(partes.segundos || 0);
        return (dias * 86400 + signo * segundos) * 1000;
    }

    function actualizarHorario(dia) {
        const entrada = dia.querySelector("[data-inicio-dia]") || inicio;
        const filas = dia.querySelector("[data-filas]");
        const fechaInicial = entrada.value.split("T")[0];
        // Calculamos sobre la hora del formulario, sin aplicar la zona del navegador.
        let hora = entrada.value ? Date.parse(`${entrada.value}Z`) : NaN;
        for (const fila of filas.rows) {
            const salida = fila.querySelector("[data-hora-actividad]");
            const eliminada = fila.querySelector('[name$="-DELETE"]').checked;
            fila.querySelector("[data-eliminar-actividad]").hidden = false;
            fila.querySelector("[data-eliminar-sin-js]").hidden = true;
            fila.hidden = eliminada;
            salida.textContent = "—";
            if (eliminada) {
                continue;
            }

            const fecha = new Date(hora);
            if (!Number.isNaN(fecha.valueOf())) {
                const [dia, reloj] = fecha.toISOString().split("T");
                const horaCorta = reloj.slice(0, 5);
                salida.textContent = dia === fechaInicial ? horaCorta : `${horaCorta} · ${dia.slice(-2)}/${dia.slice(-5, -3)}`;
            }

            if (fila.querySelector('[name$="-nombre"]').value.trim() || fila.querySelector('[name$="-id"]').value) {
                hora += duracionEnMilisegundos(fila.querySelector('[name$="-duracion"]').value);
            }
        }
    }

    function sincronizarDias() {
        datosDias.value = JSON.stringify(
            Array.from(dias.querySelectorAll("[data-inicio-dia]"), campo => campo.value)
        );
        for (const dia of dias.children) {
            const quitarDia = dia.querySelector("[data-quitar-dia]");
            if (quitarDia) {
                quitarDia.hidden = dia !== dias.lastElementChild || dia.querySelector("[data-filas]").rows.length > 0;
            }
            sincronizarBotones(dia);
        }
    }

    function sincronizarBotones(dia) {
        const limiteAlcanzado = Number(total.value) >= Number(maximo.value);
        dia.querySelector("[data-agregar]").disabled = limiteAlcanzado;
        const bloqueado = limiteAlcanzado && !filaDisponible(dia.querySelector("[data-filas]"));
        for (const boton of dia.querySelectorAll("[data-cargar-actividad]")) {
            boton.disabled = bloqueado;
        }
    }

    function resultadoCatalogo(actividad) {
        const fila = document.createElement("li");
        fila.className = "list-group-item d-flex justify-content-between align-items-center gap-2";
        const datos = document.createElement("div");
        const titulo = document.createElement("span");
        titulo.className = "d-block fw-semibold";
        titulo.textContent = actividad.nombre;
        const informacion = document.createElement("small");
        informacion.className = "d-block text-body-secondary";
        informacion.textContent = [actividad.duracion, actividad.descripcion].filter(Boolean).join(" · ");
        datos.append(titulo, informacion);
        const boton = document.createElement("button");
        boton.type = "button";
        boton.className = "btn btn-sm btn-outline-secondary";
        boton.dataset.cargarActividad = String(actividad.id);
        boton.textContent = "Cargar";
        boton.setAttribute("aria-label", `Cargar ${actividad.nombre}`);
        fila.append(datos, boton);
        return fila;
    }

    async function buscarCatalogo(dia, estado, pagina) {
        const resultados = dia.querySelector("[data-resultados-catalogo]");
        const mensaje = dia.querySelector("[data-estado-catalogo]");
        const mas = dia.querySelector("[data-mas-actividades]");
        const peticion = new AbortController();
        estado.peticion = peticion;
        mas.hidden = true;
        mensaje.textContent = "Buscando…";
        const url = new URL(urlCatalogo, window.location.origin);
        url.searchParams.set("q", estado.consulta);
        url.searchParams.set("page", pagina);
        try {
            const respuesta = await fetch(url, { signal: peticion.signal });
            if (!respuesta.ok) {
                throw new Error("No se pudo cargar el catálogo");
            }
            const datos = await respuesta.json();
            if (peticion.signal.aborted) {
                return;
            }
            for (const actividad of datos.actividades) {
                estado.actividades.set(String(actividad.id), actividad);
                resultados.append(resultadoCatalogo(actividad));
            }
            estado.siguiente = datos.siguiente;
            mas.hidden = !estado.siguiente;
            const totalResultados = estado.actividades.size;
            mensaje.textContent = totalResultados ? `Resultados mostrados: ${totalResultados}` : "No se encontraron actividades.";
            sincronizarBotones(dia);
        } catch {
            if (!peticion.signal.aborted) {
                mensaje.textContent = "No se pudo buscar. Vuelve a intentarlo.";
                mas.hidden = !estado.siguiente;
            }
        }
    }

    function programarBusqueda(campo, demora) {
        const dia = campo.closest("[data-dia]");
        const anterior = busquedas.get(dia);
        if (anterior) {
            clearTimeout(anterior.temporizador);
            anterior.peticion?.abort();
        }
        dia.querySelector("[data-resultados-catalogo]").replaceChildren();
        dia.querySelector("[data-mas-actividades]").hidden = true;
        dia.querySelector("[data-estado-catalogo]").textContent = "";
        const consulta = campo.value.trim();
        if (!consulta) {
            busquedas.delete(dia);
            return;
        }
        const estado = { consulta, actividades: new Map(), siguiente: null };
        busquedas.set(dia, estado);
        estado.temporizador = setTimeout(() => buscarCatalogo(dia, estado, 1), demora);
    }

    function campoActividad(fila, nombre) {
        return fila.querySelector(`[name$="-${nombre}"]`);
    }

    function filaDisponible(filas) {
        return Array.from(filas.rows).find(fila => {
            if (fila.hidden) {
                return false;
            }
            const duracion = campoActividad(fila, "duracion");
            return duracion.value === duracion.defaultValue
                && ["id", "nombre", "encargado", "description", "materiales"]
                    .every(campo => !campoActividad(fila, campo).value.trim());
        });
    }

    function anadirActividad(dia, actividad = null) {
        const filas = dia.querySelector("[data-filas]");
        let fila = actividad ? filaDisponible(filas) : null;
        if (!fila) {
            const indice = Number(total.value);
            if (indice >= Number(maximo.value)) {
                return;
            }
            filas.insertAdjacentHTML("beforeend", plantillaActividad.innerHTML.replaceAll("__prefix__", indice));
            fila = filas.lastElementChild;
            campoActividad(fila, "dia").value = dia.dataset.dia;
            actualizarEncargado(fila.querySelector("[data-encargado]"), nombresAsistentes());
            total.value = indice + 1;
        }
        if (actividad) {
            campoActividad(fila, "nombre").value = actividad.nombre;
            campoActividad(fila, "description").value = actividad.descripcion;
            campoActividad(fila, "materiales").value = actividad.materiales;
            campoActividad(fila, "duracion").value = actividad.duracion;
        }
        sincronizarDias();
        actualizarHorario(dia);
        campoActividad(fila, "nombre").focus();
    }

    documento.querySelector("[data-agregar-dia]").addEventListener("click", () => {
        const anterior = dias.lastElementChild.querySelector("[data-inicio-dia]") || inicio;
        if (!anterior.reportValidity()) {
            anterior.focus();
            return;
        }
        const fecha = new Date(Date.parse(`${anterior.value}Z`));
        fecha.setUTCDate(fecha.getUTCDate() + 1);
        const dia = plantillaDia.content.firstElementChild.cloneNode(true);
        dia.dataset.dia = String(dias.children.length);
        dia.querySelector("[data-titulo-dia]").textContent = `Día ${dias.children.length + 1}`;
        const entrada = dia.querySelector("[data-inicio-dia]");
        entrada.value = fecha.toISOString().slice(0, 16);
        dias.append(dia);
        sincronizarDias();
        entrada.focus();
    });

    grupo.addEventListener("change", actualizarGrupo);
    rama.addEventListener("change", actualizarRama);
    asistentes.addEventListener("input", () => {
        const nombres = nombresAsistentes();
        for (const selector of dias.querySelectorAll("[data-encargado]")) {
            actualizarEncargado(selector, nombres);
        }
    });
    documento.addEventListener("input", ({ target }) => {
        if (target === inicio) {
            actualizarHorario(dias.firstElementChild);
        } else if (target.matches("[data-buscar-actividad]")) {
            programarBusqueda(target, 240);
        } else if (dias.contains(target)) {
            if (target.matches("[data-inicio-dia]")) {
                sincronizarDias();
            }
            actualizarHorario(target.closest("[data-dia]"));
        }
    });
    dias.addEventListener("keydown", event => {
        if (event.key === "Enter" && event.target.matches("[data-buscar-actividad]")) {
            event.preventDefault();
            programarBusqueda(event.target, 0);
        }
    });
    dias.addEventListener("click", ({ target }) => {
        const boton = target.closest("button");
        if (!boton) {
            return;
        }

        const dia = boton.closest("[data-dia]");
        const filas = dia.querySelector("[data-filas]");
        if (boton.matches("[data-agregar]")) {
            anadirActividad(dia);
        } else if (boton.matches("[data-cargar-actividad]")) {
            const actividad = busquedas.get(dia)?.actividades.get(boton.dataset.cargarActividad);
            if (actividad) {
                anadirActividad(dia, actividad);
            }
        } else if (boton.matches("[data-mas-actividades]")) {
            const estado = busquedas.get(dia);
            if (estado?.siguiente) {
                buscarCatalogo(dia, estado, estado.siguiente);
            }
        } else if (boton.matches("[data-quitar-dia]")) {
            if (dia === dias.lastElementChild && filas.rows.length === 0) {
                const estado = busquedas.get(dia);
                clearTimeout(estado?.temporizador);
                estado?.peticion?.abort();
                dia.remove();
                sincronizarDias();
                documento.querySelector("[data-agregar-dia]").focus();
            }
        } else if (boton.matches("[data-eliminar-actividad]")) {
            if (!window.confirm("¿Seguro que quieres eliminar esta actividad al guardar?")) {
                return;
            }
            const fila = boton.closest("tr");
            fila.querySelector('[name$="-DELETE"]').checked = true;
            actualizarHorario(dia);
            const siguiente = Array.from(filas.rows).slice(fila.sectionRowIndex + 1).find(row => !row.hidden);
            const destino = siguiente?.querySelector("[data-eliminar-actividad]") || dia.querySelector("[data-agregar]");
            destino.focus();
        }
    });
    actualizarGrupo();
    actualizarRama();
    sincronizarDias();
    for (const dia of dias.children) {
        actualizarHorario(dia);
    }
}
