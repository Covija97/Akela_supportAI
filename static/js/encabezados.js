{
    const editor = document.querySelector("[data-editor-encabezado]");
    const lista = editor.querySelector("[data-lista-logos]");
    const vista = editor.querySelector("[data-vista-previa]");
    const plantilla = editor.querySelector("[data-plantilla-logo]");
    const agregar = editor.querySelector("[data-agregar-logo]");
    const total = editor.querySelector('[name$="-TOTAL_FORMS"]');
    const maximo = Number(editor.querySelector('[name$="-MAX_NUM_FORMS"]').value);
    const archivosLocales = new Map();

    function filasVisibles() {
        return [...lista.querySelectorAll("[data-fila-logo]:not([hidden])")];
    }

    function posicion(fila) {
        return Number(fila.querySelector('[name$="-ORDER"]').value) || Infinity;
    }

    function actualizarVista() {
        const filas = filasVisibles();
        agregar.disabled = filas.length >= maximo;
        const imagenes = [];
        for (const fila of filas.sort((a, b) => posicion(a) - posicion(b))) {
            const origen = archivosLocales.get(fila) || fila.querySelector("[data-logo-existente]")?.href;
            if (origen) {
                const imagen = new Image();
                imagen.src = origen;
                imagen.alt = fila.querySelector('[name$="-descripcion"]').value;
                imagenes.push(imagen);
            }
        }
        if (imagenes.length) {
            vista.replaceChildren(...imagenes);
        } else {
            vista.textContent = "Selecciona un logo para ver cómo quedará el encabezado.";
        }
    }

    function prepararFila(fila) {
        fila.querySelector("[data-quitar-sin-js]").hidden = true;
        fila.querySelector("[data-quitar-logo]").hidden = false;
        fila.hidden = fila.querySelector('[name$="-DELETE"]').checked;
    }

    agregar.addEventListener("click", () => {
        if (filasVisibles().length >= maximo) {
            return;
        }
        lista.insertAdjacentHTML("beforeend", plantilla.innerHTML.replaceAll("__prefix__", total.value));
        total.value = Number(total.value) + 1;
        const fila = lista.lastElementChild;
        prepararFila(fila);
        fila.querySelector('input[type="file"]').focus();
        actualizarVista();
    });

    lista.addEventListener("input", (evento) => {
        const campo = evento.target;
        if (campo.type === "file") {
            const fila = campo.closest("[data-fila-logo]");
            const actual = archivosLocales.get(fila);
            if (actual) {
                URL.revokeObjectURL(actual);
                archivosLocales.delete(fila);
            }
            if (campo.files.length) {
                archivosLocales.set(fila, URL.createObjectURL(campo.files[0]));
                const orden = fila.querySelector('[name$="-ORDER"]');
                if (!orden.value) {
                    const ocupadas = filasVisibles().map(posicion).filter(Number.isFinite);
                    orden.value = Math.max(0, ...ocupadas) + 1;
                }
            }
        }
        actualizarVista();
    });

    lista.addEventListener("click", (evento) => {
        const boton = evento.target.closest("[data-quitar-logo]");
        if (!boton) {
            return;
        }
        const fila = boton.closest("[data-fila-logo]");
        const actual = archivosLocales.get(fila);
        if (actual) {
            URL.revokeObjectURL(actual);
            archivosLocales.delete(fila);
        }
        fila.querySelector('[name$="-DELETE"]').checked = true;
        fila.querySelector('input[type="file"]').value = "";
        fila.querySelector('[name$="-ORDER"]').value = "";
        fila.hidden = true;
        actualizarVista();
        agregar.focus();
    });

    agregar.hidden = false;
    for (const fila of filasVisibles()) {
        prepararFila(fila);
    }
    actualizarVista();
}
