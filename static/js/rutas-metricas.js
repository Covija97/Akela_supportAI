{
    const pagina = document.querySelector("[data-relieve-rutas]");
    const formato = new Intl.NumberFormat("es-ES", { maximumFractionDigits: 2 });
    const radianes = grados => grados * Math.PI / 180;
    let relieve;

    function distanciaEntre([latitudA, longitudA], [latitudB, longitudB]) {
        const latitud = Math.sin(radianes(latitudB - latitudA) / 2);
        const longitud = Math.sin(radianes(longitudB - longitudA) / 2);
        const a = latitud ** 2 + Math.cos(radianes(latitudA)) * Math.cos(radianes(latitudB)) * longitud ** 2;
        return 2 * 6371008.8 * Math.asin(Math.sqrt(Math.min(1, a)));
    }

    async function cargarRelieve() {
        const imagen = new Image();
        imagen.src = pagina.dataset.relieveRutas;
        await imagen.decode();
        const lienzo = document.createElement("canvas");
        lienzo.width = imagen.naturalWidth;
        lienzo.height = imagen.naturalHeight;
        const contexto = lienzo.getContext("2d");
        contexto.drawImage(imagen, 0, 0);
        return contexto.getImageData(0, 0, lienzo.width, lienzo.height);
    }

    function altitudEn([latitud, longitud], imagen) {
        // Cuadrícula Web Mercator de zoom 9, con origen en la tesela 244/195.
        const escala = 256 * 2 ** 9;
        const x = Math.floor((longitud + 180) / 360 * escala) - 244 * 256;
        const y = Math.floor((1 - Math.asinh(Math.tan(radianes(latitud))) / Math.PI) / 2 * escala) - 195 * 256;
        if (x < 0 || y < 0 || x >= imagen.width || y >= imagen.height) {
            return null;
        }
        const indice = (y * imagen.width + x) * 4;
        return imagen.data[indice] * 256 + imagen.data[indice + 1] - 32768;
    }

    function medirRelieve(puntos, tramos, distancia, imagen) {
        let anterior = altitudEn(puntos[0], imagen);
        if (anterior === null) {
            return null;
        }
        let minima = anterior;
        let maxima = anterior;
        let subida = 0;
        let recorrida = 0;
        const perfil = [[0, anterior]];
        const paso = Math.max(200, distancia / 10000);
        for (const [indice, metros] of tramos.entries()) {
            const [latitud, longitud] = puntos[indice];
            const [latitudFinal, longitudFinal] = puntos[indice + 1];
            const muestras = Math.max(1, Math.ceil(metros / paso));
            for (let muestra = 1; muestra <= muestras; muestra++) {
                const fraccion = muestra / muestras;
                const altitud = altitudEn([
                    latitud + (latitudFinal - latitud) * fraccion,
                    longitud + (longitudFinal - longitud) * fraccion,
                ], imagen);
                if (altitud === null) {
                    return null;
                }
                minima = Math.min(minima, altitud);
                maxima = Math.max(maxima, altitud);
                subida += Math.max(0, altitud - anterior);
                anterior = altitud;
                perfil.push([recorrida + metros * fraccion, altitud]);
            }
            recorrida += metros;
        }
        return { minima, maxima, subida, perfil };
    }

    function dibujarPerfil(lienzo, medidas) {
        const ancho = lienzo.clientWidth;
        const alto = lienzo.clientHeight;
        if (!ancho || !alto) {
            return;
        }
        const escala = window.devicePixelRatio || 1;
        lienzo.width = ancho * escala;
        lienzo.height = alto * escala;
        const contexto = lienzo.getContext("2d");
        contexto.scale(escala, escala);
        const izquierda = 48;
        const derecha = ancho - 12;
        const arriba = 14;
        const abajo = alto - 23;
        const distancia = medidas.perfil.at(-1)[0] || 1;
        const inferior = medidas.minima === medidas.maxima ? medidas.minima - 5 : medidas.minima;
        const superior = medidas.minima === medidas.maxima ? medidas.maxima + 5 : medidas.maxima;
        const x = metros => izquierda + metros / distancia * (derecha - izquierda);
        const y = metros => abajo - (metros - inferior) / (superior - inferior) * (abajo - arriba);

        contexto.font = "11px system-ui, sans-serif";
        contexto.fillStyle = "#495057";
        contexto.textAlign = "right";
        contexto.textBaseline = "middle";
        for (const altura of [inferior, (inferior + superior) / 2, superior]) {
            contexto.strokeStyle = "#d9e3dd";
            contexto.beginPath();
            contexto.moveTo(izquierda, y(altura));
            contexto.lineTo(derecha, y(altura));
            contexto.stroke();
            contexto.fillText(`${Math.round(altura)} m`, izquierda - 5, y(altura));
        }

        contexto.beginPath();
        contexto.moveTo(x(0), y(medidas.perfil[0][1]));
        for (const [metros, altura] of medidas.perfil.slice(1)) {
            contexto.lineTo(x(metros), y(altura));
        }
        contexto.strokeStyle = "#28644b";
        contexto.lineWidth = 2;
        contexto.stroke();
        contexto.lineTo(x(medidas.perfil.at(-1)[0]), abajo);
        contexto.lineTo(izquierda, abajo);
        contexto.closePath();
        contexto.fillStyle = "rgb(40 100 75 / 14%)";
        contexto.fill();

        contexto.fillStyle = "#495057";
        contexto.textAlign = "left";
        contexto.fillText("0", izquierda, alto - 10);
        contexto.textAlign = "right";
        const distanciaFinal = medidas.perfil.at(-1)[0];
        contexto.fillText(distanciaFinal < 1000 ? `${Math.round(distanciaFinal)} m`
            : `${formato.format(distanciaFinal / 1000)} km`, derecha, alto - 10);
    }

    function prepararIndicadores(contenedor) {
        const distancia = contenedor.querySelector("[data-distancia]");
        const altitud = contenedor.querySelector("[data-altitud]");
        const desnivel = contenedor.querySelector("[data-desnivel]");
        const estado = contenedor.querySelector("[data-estado-relieve]");
        const grafica = contenedor.querySelector("[data-perfil-alturas]");
        const lienzo = grafica.querySelector("canvas");
        let revision = 0;
        let perfil;
        new ResizeObserver(() => {
            if (perfil) {
                dibujarPerfil(lienzo, perfil);
            }
        }).observe(lienzo);
        const metros = valor => `${formato.format(valor)} m`;
        return async puntos => {
            const actual = ++revision;
            perfil = null;
            grafica.hidden = true;
            altitud.textContent = desnivel.textContent = distancia.textContent = "—";
            estado.hidden = true;
            if (!Array.isArray(puntos) || puntos.length < 2 || !puntos.every(punto =>
                Array.isArray(punto) && punto.length === 2 && punto.every(Number.isFinite)
            )) {
                return;
            }
            const tramos = puntos.slice(1).map((punto, indice) => distanciaEntre(puntos[indice], punto));
            const longitud = tramos.reduce((total, tramo) => total + tramo, 0);
            distancia.textContent = longitud < 1000 ? metros(Math.round(longitud)) : `${formato.format(longitud / 1000)} km`;
            estado.textContent = "Calculando el relieve…";
            estado.hidden = false;
            try {
                relieve ??= cargarRelieve().catch(error => {
                    relieve = null;
                    throw error;
                });
                const imagen = await relieve;
                if (actual !== revision) {
                    return;
                }
                const medidas = medirRelieve(puntos, tramos, longitud, imagen);
                if (medidas) {
                    altitud.textContent = `${formato.format(medidas.minima)} / ${metros(medidas.maxima)}`;
                    desnivel.textContent = metros(medidas.subida);
                    perfil = medidas;
                    grafica.hidden = false;
                    dibujarPerfil(lienzo, perfil);
                    estado.hidden = true;
                } else {
                    estado.textContent = "El relieve de algún tramo queda fuera de la cobertura disponible.";
                }
            } catch {
                if (actual === revision) {
                    estado.textContent = "No se pudieron cargar las altitudes.";
                }
            }
        };
    }

    const campo = pagina.elements?.puntos;
    if (campo) {
        const actualizar = prepararIndicadores(pagina);
        function leerPuntos() {
            try {
                actualizar(JSON.parse(campo.value));
            } catch {
                actualizar([]);
            }
        }
        campo.addEventListener("input", leerPuntos);
        leerPuntos();
    } else {
        const rutas = JSON.parse(document.getElementById("trazados-rutas").textContent);
        for (const ruta of rutas) {
            prepararIndicadores(document.getElementById(`ruta-${ruta.id}`))(ruta.puntos);
        }
    }
}
