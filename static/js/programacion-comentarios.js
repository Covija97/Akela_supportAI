{
    const editor = document.querySelector("[data-editor-programacion]");
    const documento = editor.querySelector("[data-documento-programacion]");
    const panel = editor.querySelector("#panel-comentarios-programacion");
    const titulo = panel.querySelector("h2");
    const contenido = panel.querySelector("[data-panel-contenido]");
    const estado = panel.querySelector("[data-estado-comentarios]");
    let abierto;

    function mostrarEstado(mensaje) {
        estado.textContent = mensaje;
        estado.hidden = !mensaje;
    }

    function cerrarPanel(devolverFoco = true) {
        const enlace = abierto.enlace;
        abierto = null;
        enlace.setAttribute("aria-expanded", "false");
        panel.hidden = true;
        contenido.replaceChildren();
        if (devolverFoco) {
            enlace.focus();
        }
    }

    function alinearPanel() {
        if (!abierto) {
            return;
        }
        const fila = abierto.enlace.closest("tr");
        if (fila.hidden) {
            cerrarPanel(false);
            return;
        }
        const desplazamiento = fila.getBoundingClientRect().top - editor.getBoundingClientRect().top;
        panel.style.setProperty("--comentarios-desplazamiento", `${Math.max(0, desplazamiento)}px`);
    }

    async function cargarContenido(solicitud, url, opciones, error, borrador) {
        try {
            const respuesta = await fetch(url, { ...opciones, redirect: "error", cache: "no-store" });
            if (!respuesta.ok && respuesta.status !== 422) {
                throw new Error("Respuesta de comentarios no disponible");
            }
            const html = new DOMParser().parseFromString(await respuesta.text(), "text/html");
            const fragmento = html.querySelector("[data-contenido-comentarios]");
            if (!fragmento) {
                throw new Error("Contenido de comentarios no disponible");
            }
            const pendientes = Number(fragmento.dataset.totalPendientes);
            const contador = solicitud.enlace.querySelector("[data-contador-comentarios]");
            contador.textContent = pendientes === 1 ? "1 pendiente" : `${pendientes} pendientes`;
            contador.classList.toggle("d-none", pendientes === 0);
            if (abierto === solicitud) {
                contenido.replaceChildren(fragmento);
                mostrarEstado("");
                if (opciones.method === "POST") {
                    const campo = contenido.querySelector("textarea");
                    if (campo && borrador !== undefined) {
                        campo.value = borrador;
                    }
                    (campo ?? titulo).focus({ preventScroll: true });
                }
            }
        } catch {
            if (abierto === solicitud) {
                mostrarEstado(error);
            }
        }
    }

    for (const enlace of documento.querySelectorAll("[data-ver-comentarios]")) {
        enlace.setAttribute("aria-controls", panel.id);
        enlace.setAttribute("aria-expanded", "false");
    }

    documento.addEventListener("click", (evento) => {
        const enlace = evento.target.closest("[data-ver-comentarios]");
        if (!enlace || evento.ctrlKey || evento.metaKey || evento.shiftKey || evento.altKey) {
            return;
        }
        evento.preventDefault();
        if (abierto?.enlace === enlace) {
            titulo.focus({ preventScroll: true });
            return;
        }
        abierto?.enlace.setAttribute("aria-expanded", "false");
        abierto = { enlace };
        enlace.setAttribute("aria-expanded", "true");
        contenido.replaceChildren();
        mostrarEstado("Cargando comentarios…");
        panel.hidden = false;
        alinearPanel();
        titulo.focus({ preventScroll: true });
        cargarContenido(abierto, enlace.dataset.verComentarios, {}, "No se pudieron cargar los comentarios.");
    });

    panel.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        const formulario = evento.target;
        const solicitud = abierto;
        if (solicitud.enviando) {
            return;
        }
        solicitud.enviando = true;
        const resolver = formulario.matches("[data-resolver-comentario]");
        const borrador = resolver ? contenido.querySelector("textarea")?.value : undefined;
        const botones = [...contenido.querySelectorAll("button[type=submit]:enabled")];
        for (const boton of botones) {
            boton.disabled = true;
        }
        mostrarEstado(resolver ? "Marcando como corregido…" : "Publicando comentario…");
        await cargarContenido(solicitud, formulario.action, {
            method: "POST",
            body: new FormData(formulario),
        }, resolver ? "No se pudo marcar el comentario como corregido." : "No se pudo confirmar la publicación del comentario.", borrador);
        for (const boton of botones) {
            boton.disabled = false;
        }
        solicitud.enviando = false;
    });

    panel.querySelector("[data-cerrar-comentarios]").addEventListener("click", () => cerrarPanel());
    panel.addEventListener("keydown", (evento) => {
        if (evento.key === "Escape") {
            cerrarPanel();
        }
    });
    new ResizeObserver(alinearPanel).observe(documento);
    documento.addEventListener("toggle", alinearPanel, true);
}
