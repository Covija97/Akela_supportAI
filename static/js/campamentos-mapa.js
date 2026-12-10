{
    const pagina = document.querySelector("[data-campamentos]");
    const lienzo = pagina.querySelector("[data-mapa-campamentos]");
    const estado = pagina.querySelector("[data-estado-mapa]");
    const leaflet = window.L;
    const centroInicial = [37.26, -6.95];
    let mapa = null;
    let icono = null;

    if (leaflet) {
        mapa = leaflet.map(lienzo, { scrollWheelZoom: true }).setView(centroInicial, 8);
        const referencias = mapa.createPane("referencias");
        referencias.style.zIndex = "350";
        referencias.style.pointerEvents = "none";
        const vistaAerea = leaflet.tileLayer("https://tms-pnoa-ma.idee.es/1.0.0/pnoa-ma/{z}/{x}/{-y}.jpeg", {
            maxZoom: 19,
            attribution: '<a href="https://pnoa.ign.es/pnoa-imagen/ortofotos-pnoa-maxima-actualidad">PNOA cedido por &copy; Instituto Geográfico Nacional</a>',
        });
        const nombresPueblos = leaflet.tileLayer("https://tms-ign-base.idee.es/1.0.0/IGNBaseOrto/{z}/{x}/{-y}.png", {
            maxZoom: 19,
            pane: "referencias",
            attribution: '<a href="https://www.ign.es/web/ign/portal/ide-area-nodo-ide-ign">&copy; IGN España, nombres y referencias</a>',
        });
        const mapaCalles = leaflet.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            referrerPolicy: "strict-origin-when-cross-origin",
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
        });
        for (const capa of [vistaAerea, mapaCalles]) {
            let cargado = false;
            capa.on("add", () => {
                cargado = false;
                estado.hidden = true;
            });
            capa.on("tileload", () => {
                cargado = true;
                estado.hidden = true;
            });
            capa.on("tileerror", () => {
                if (!cargado && mapa.hasLayer(capa)) {
                    estado.textContent = "No se ha podido cargar el fondo del mapa.";
                    estado.hidden = false;
                }
            });
        }
        const vistaAereaRotulada = leaflet.layerGroup([vistaAerea, nombresPueblos]).addTo(mapa);
        leaflet.control.layers({ "Vista aérea": vistaAereaRotulada, "Mapa de calles": mapaCalles }).addTo(mapa);
        icono = leaflet.divIcon({
            className: "campamentos-marcador",
            iconSize: [20, 20],
            iconAnchor: [10, 10],
            popupAnchor: [0, -12],
        });
    } else {
        lienzo.hidden = true;
        estado.textContent = "El mapa no está disponible en este momento.";
        estado.hidden = false;
    }

    function contenidoMarcador(ficha) {
        const contenido = document.createElement("div");
        const titulo = document.createElement("strong");
        titulo.textContent = ficha.querySelector("[data-nombre-lugar]").textContent;
        contenido.append(titulo, ficha.querySelector("[data-instalaciones-lugar]").cloneNode(true));
        const enlace = ficha.querySelector("[data-ficha-lugar]");
        if (enlace) {
            contenido.append(enlace.cloneNode(true));
        }
        return contenido;
    }

    function iniciarListado() {
        const buscador = pagina.querySelector("[data-buscar-lugar]");
        const sinResultados = pagina.querySelector("[data-sin-resultados]");
        const puntos = JSON.parse(document.getElementById("puntos-campamentos").textContent);
        const capa = mapa ? leaflet.layerGroup().addTo(mapa) : null;
        const normalizar = texto => texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase().trim();
        const fichas = puntos.map(punto => {
            const ficha = document.getElementById(`lugar-${punto.id}`);
            const nombre = ficha.querySelector("[data-nombre-lugar]").textContent;
            const ubicacion = ficha.querySelector("[data-ubicacion-lugar]")?.textContent || "";
            const detalles = ficha.querySelector("details");
            const coords = [punto.latitud, punto.longitud];
            let marcador = null;
            if (mapa) {
                marcador = leaflet.marker(coords, { title: nombre, icon: icono })
                    .bindPopup(contenidoMarcador(ficha), { maxHeight: 240 });
                marcador.on("popupopen", () => {
                    detalles.open = true;
                });
                const ver = ficha.querySelector("[data-ver-lugar]");
                ver.hidden = false;
                ver.addEventListener("click", () => {
                    mapa.setView(coords, 14);
                    marcador.openPopup();
                    lienzo.scrollIntoView({ block: "nearest" });
                });
            }
            return {
                ficha, marcador, coords,
                texto: normalizar(`${nombre} ${ubicacion} ${ficha.querySelector("[data-instalaciones-lugar]").textContent}`),
            };
        });

        function filtrar() {
            const consulta = normalizar(buscador?.value || "");
            const visibles = [];
            capa?.clearLayers();
            for (const { ficha, marcador, coords, texto } of fichas) {
                const coincide = texto.includes(consulta);
                ficha.hidden = !coincide;
                if (coincide) {
                    visibles.push(coords);
                    if (marcador) {
                        capa.addLayer(marcador);
                    }
                }
            }
            sinResultados.hidden = !consulta || visibles.length > 0;
            if (mapa && visibles.length > 0) {
                mapa.fitBounds(visibles, { padding: [24, 24], maxZoom: 14 });
            }
        }

        if (buscador) {
            buscador.hidden = false;
            let pendiente;
            buscador.addEventListener("input", () => {
                clearTimeout(pendiente);
                pendiente = setTimeout(filtrar, 180);
            });
        }
        filtrar();
        const seleccionada = fichas.find(({ ficha }) => `#${ficha.id}` === window.location.hash);
        if (seleccionada) {
            seleccionada.ficha.querySelector("details").open = true;
            if (mapa) {
                mapa.setView(seleccionada.coords, 14);
                seleccionada.marcador.openPopup();
            }
        }
    }

    function iniciarEdicion() {
        const latitud = pagina.elements.latitud;
        const longitud = pagina.elements.longitud;
        let marcador = null;

        function actualizarMarcador(centrar = false) {
            const coords = [Number(latitud.value), Number(longitud.value)];
            if (!latitud.value || !longitud.value || !latitud.checkValidity() || !longitud.checkValidity()) {
                marcador?.remove();
                marcador = null;
                return;
            }
            if (marcador) {
                marcador.setLatLng(coords);
            } else {
                marcador = leaflet.marker(coords, { icon: icono, title: "Ubicación del campamento" }).addTo(mapa);
            }
            if (centrar) {
                mapa.setView(coords, 14);
            }
        }

        mapa.on("click", ({ latlng }) => {
            const punto = latlng.wrap();
            latitud.value = punto.lat.toFixed(6);
            longitud.value = punto.lng.toFixed(6);
            actualizarMarcador();
        });
        for (const campo of [latitud, longitud]) {
            campo.addEventListener("change", () => actualizarMarcador(true));
        }
        actualizarMarcador(true);
    }

    function consultarRutas() {
        const trazados = JSON.parse(document.getElementById("trazados-rutas").textContent);
        const lineas = leaflet.featureGroup().addTo(mapa);
        let seleccionada;
        for (const ruta of trazados) {
            const linea = leaflet.polyline(ruta.puntos, { color: "#28644b", weight: 5 }).addTo(lineas);
            function mostrar() {
                seleccionada?.setStyle({ color: "#28644b", weight: 5 });
                seleccionada = linea.setStyle({ color: "#d05a24", weight: 7 }).bringToFront();
                mapa.fitBounds(linea.getBounds(), { padding: [24, 24], maxZoom: 17 });
            }
            linea.on("click", mostrar);
            if (window.location.hash === `#ruta-${ruta.id}`) {
                mostrar();
            }
        }
        if (!seleccionada && lineas.getLayers().length) {
            mapa.fitBounds(lineas.getBounds(), { padding: [24, 24], maxZoom: 16 });
        }
    }

    function dibujarRuta() {
        const campo = pagina.elements.puntos;
        const deshacer = pagina.querySelector("[data-deshacer-punto]");
        const contador = pagina.querySelector("[data-puntos-ruta]");
        let puntos = [];
        try {
            const datos = JSON.parse(campo.value);
            if (Array.isArray(datos)) {
                puntos = datos.filter(punto => Array.isArray(punto) && punto.length === 2
                    && punto.every(Number.isFinite) && Math.abs(punto[0]) <= 90 && Math.abs(punto[1]) <= 180);
            }
        } catch {
            // Una coordenada introducida en un envío no válido puede corregirse en el mapa.
        }
        const linea = leaflet.polyline([], { color: "#d05a24", weight: 5 }).addTo(mapa);
        const marcas = leaflet.layerGroup().addTo(mapa);
        function actualizar() {
            campo.value = JSON.stringify(puntos);
            campo.dispatchEvent(new Event("input"));
            linea.setLatLngs(puntos);
            marcas.clearLayers();
            for (const punto of puntos) {
                leaflet.circleMarker(punto, { radius: 5, color: "#28644b", fillOpacity: 1, interactive: false })
                    .addTo(marcas);
            }
            deshacer.disabled = !puntos.length;
            contador.textContent = puntos.length === 1 ? "1 punto" : `${puntos.length} puntos`;
        }
        deshacer.hidden = false;
        deshacer.addEventListener("click", () => {
            puntos.pop();
            actualizar();
        });
        mapa.on("click", ({ latlng }) => {
            const punto = latlng.wrap();
            puntos.push([Number(punto.lat.toFixed(6)), Number(punto.lng.toFixed(6))]);
            actualizar();
        });
        actualizar();
        if (puntos.length) {
            mapa.fitBounds(linea.getBounds(), { padding: [24, 24], maxZoom: 17 });
        }
    }

    const modo = lienzo.dataset.mapaCampamentos;
    if (modo === "consulta") {
        iniciarListado();
    } else if (mapa && modo === "edicion") {
        iniciarEdicion();
    } else if (mapa && modo === "rutas") {
        consultarRutas();
    } else if (mapa && modo === "editar-ruta") {
        dibujarRuta();
    }
}
