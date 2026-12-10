const slogans = [
    "Cada reunión es una oportunidad para crecer",
    "Conecta tu grupo, coordina tus aventuras",
    "De la planificación a la aventura sin complicaciones",
    "Donde la planificación se encuentra con la aventura",
    "El perfecto aliado de un responsable",
    "Gestionar tu grupo scout nunca fue tan fácil",
    "Haz que cada reunión cuente",
    "La tecnología que impulsa el espíritu scout",
    "Liderar es más fácil cuando tienes una buena herramienta",
    "Menos papeleo, más exploración",
    "Más acción, menos complicación",
    "Organiza la aventura, vive el espíritu scout",
    "Organiza tus actividades y deja que la aventura fluya",
    "Planifica con propósito, lidera con pasión",
    "Tu grupo, tu historia, tu herramienta scout",
    "Transforma la planificación en experiencias memorables",
    "Un líder preparado inspira grandes aventuras",
    "Cada campamento comienza con una buena organización",
    "Simplifica la gestión, amplifica la diversión",
    "Simplifica tu labor, potencia tu grupo",
    "El JEYMA es el mejor grupo de España"
];

const frase = document.getElementById("slogan");
const movimientoReducido = window.matchMedia("(prefers-reduced-motion: reduce)");

if (frase && !movimientoReducido.matches) {
    let indice = Math.max(0, slogans.indexOf(frase.textContent.trim()));
    function escribir(posicion) {
        frase.textContent = slogans[indice].slice(0, posicion);
        if (posicion < slogans[indice].length) {
            setTimeout(escribir, 100, posicion + 1);
        } else {
            setTimeout(borrar, 3200);
        }
    }

    function borrar() {
        if (movimientoReducido.matches) {
            frase.textContent = slogans[indice];
            return;
        }
        frase.textContent = frase.textContent.slice(0, -1);
        if (frase.textContent) {
            setTimeout(borrar, 50);
        } else {
            indice = (indice + 1) % slogans.length;
            escribir(1);
        }
    }

    setTimeout(borrar, 3200);
}
