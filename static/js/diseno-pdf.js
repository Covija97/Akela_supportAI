{
    const editor = document.querySelector("[data-editor-pdf]");
    const hoja = editor.querySelector(".pdf-editor-hoja");
    const campos = editor.elements;
    const selectorColor = editor.querySelector("[data-pdf-color]");
    const paginaNumero = editor.querySelector("[data-pdf-numero]");
    const pestanas = [...editor.querySelectorAll("[data-pdf-pestana]")];
    const ejemploColorRama = "#f6ecd1";
    const ajustes = {
        tamano_fuente: "--pdf-fuente",
        margen_lateral: "--pdf-lateral",
        margen_superior: "--pdf-superior",
        alto_encabezado: "--pdf-alto-encabezado",
    };

    function actualizarHoja() {
        for (const [nombre, variable] of Object.entries(ajustes)) {
            const valor = campos[nombre].value;
            hoja.style.setProperty(variable, valor);
            editor.querySelector(`[data-pdf-valor="${nombre}"]`).value = valor;
        }
        const color = campos.color_tablas.value.trim();
        const colorVisible = /^#[0-9a-f]{6}$/i.test(color) ? color : ejemploColorRama;
        hoja.style.setProperty("--pdf-color-tablas", colorVisible);
        selectorColor.value = colorVisible;
        paginaNumero.hidden = !campos.numerar_paginas.checked;
    }

    function mostrarPagina(pagina) {
        for (const pestana of pestanas) {
            pestana.setAttribute("aria-pressed", String(pestana.dataset.pdfPestana === pagina));
        }
        for (const muestra of editor.querySelectorAll("[data-pdf-pagina]")) {
            muestra.hidden = muestra.dataset.pdfPagina !== pagina;
        }
        const indice = pestanas.findIndex(pestana => pestana.dataset.pdfPestana === pagina);
        paginaNumero.textContent = `Página ${indice + 1}/${pestanas.length}`;
    }

    for (const pestana of pestanas) {
        pestana.addEventListener("click", () => mostrarPagina(pestana.dataset.pdfPestana));
    }
    editor.querySelector("[data-pdf-enfocar]").addEventListener("click", (evento) => {
        document.getElementById(evento.currentTarget.dataset.pdfEnfocar).focus();
    });
    selectorColor.addEventListener("input", () => {
        campos.color_tablas.value = selectorColor.value;
    });
    editor.querySelector("[data-pdf-color-rama]").addEventListener("click", () => {
        campos.color_tablas.value = "";
        actualizarHoja();
    });
    campos.titulo.addEventListener("invalid", () => mostrarPagina("portada"));
    editor.addEventListener("input", actualizarHoja);
    actualizarHoja();
}
