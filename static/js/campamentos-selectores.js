{
    const formulario = document.querySelector("[data-catalogo-localidades]");
    const provincia = formulario.elements.provincia;
    const municipio = formulario.elements.localidad;
    const buscarProvincia = provincia.closest(".campamentos-selector").querySelector('input[type="search"]');
    const buscarMunicipio = municipio.closest(".campamentos-selector").querySelector('input[type="search"]');
    const estado = formulario.querySelector("[data-estado-localidades]");
    const opciones = selector => Array.from(selector.options, opcion => [opcion.value, opcion.text]);
    const normalizar = texto => texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().trim();

    const provincias = opciones(provincia);
    let municipios = opciones(municipio);
    let catalogo;
    let cambio = 0;

    function filtrar(selector, lista, texto) {
        const elegido = selector.value;
        const consulta = normalizar(texto);
        const opcionesVisibles = lista.filter(([codigo, nombre]) =>
            !codigo || codigo === elegido || normalizar(nombre).includes(consulta)
        );
        selector.replaceChildren(...opcionesVisibles.map(([codigo, nombre]) =>
            new Option(nombre, codigo, false, codigo === elegido)
        ));
        if (opcionesVisibles.length === 1 && consulta) {
            selector.options[0].text = "Sin coincidencias";
        }
    }

    function actualizarResumen(selector) {
        selector.closest(".campamentos-selector").querySelector("[data-abrir-selector]").textContent =
            (selector.selectedOptions[0] || selector.options[0])?.text || "";
    }

    function abrirSelector(contenedor, abierto) {
        contenedor.querySelector(".campamentos-selector-opciones").hidden = !abierto;
        contenedor.querySelector("[data-abrir-selector]").setAttribute("aria-expanded", String(abierto));
    }

    for (const [selector, buscador] of [[provincia, buscarProvincia], [municipio, buscarMunicipio]]) {
        const desplegable = selector.closest(".campamentos-selector");
        const resumen = desplegable.querySelector("[data-abrir-selector]");
        desplegable.classList.add("campamentos-selector-activo");
        abrirSelector(desplegable, false);
        resumen.hidden = false;
        buscador.hidden = false;
        selector.size = 5;
        actualizarResumen(selector);
        resumen.addEventListener("click", () => {
            const abierto = resumen.getAttribute("aria-expanded") !== "true";
            abrirSelector(desplegable, abierto);
            if (abierto && !buscador.disabled) {
                buscador.focus();
            }
        });
        desplegable.addEventListener("keydown", evento => {
            if (evento.key === "Escape") {
                abrirSelector(desplegable, false);
                resumen.focus();
            }
        });
        document.addEventListener("pointerdown", evento => {
            if (!desplegable.contains(evento.target)) {
                abrirSelector(desplegable, false);
            }
        });
        selector.addEventListener("change", () => {
            actualizarResumen(selector);
            abrirSelector(desplegable, false);
            resumen.focus();
        });
        buscador.addEventListener("keydown", evento => {
            if (evento.key === "Enter") {
                evento.preventDefault();
                selector.focus();
            }
        });
    }
    buscarProvincia.addEventListener("input", () => filtrar(provincia, provincias, buscarProvincia.value));
    buscarMunicipio.addEventListener("input", () => filtrar(municipio, municipios, buscarMunicipio.value));
    buscarMunicipio.disabled = municipio.disabled = !provincia.value;

    provincia.addEventListener("change", async () => {
        const actual = ++cambio;
        const codigo = provincia.value;
        buscarMunicipio.value = "";
        buscarMunicipio.disabled = municipio.disabled = true;
        municipio.replaceChildren(new Option("Selecciona un municipio", "", false, true));
        abrirSelector(municipio.closest(".campamentos-selector"), false);
        actualizarResumen(municipio);
        estado.hidden = true;
        if (!codigo) {
            return;
        }
        try {
            catalogo ??= fetch(formulario.dataset.catalogoLocalidades).then(respuesta => {
                if (!respuesta.ok) {
                    throw new Error("No se pudo cargar el catálogo de municipios");
                }
                return respuesta.json();
            }).catch(error => {
                catalogo = null;
                throw error;
            });
            const datos = await catalogo;
            if (actual === cambio) {
                municipios = [["", "Selecciona un municipio"], ...Object.entries(datos[codigo].municipios)];
                filtrar(municipio, municipios, "");
                buscarMunicipio.disabled = municipio.disabled = false;
            }
        } catch {
            if (actual === cambio) {
                estado.textContent = "No se pudieron cargar los municipios. Vuelve a elegir la provincia.";
                estado.hidden = false;
            }
        }
    });
}
