for (const boton of document.querySelectorAll("[data-confirmar-borrado]")) {
    boton.addEventListener("click", () => {
        document.getElementById(boton.dataset.confirmarBorrado).showModal();
    });
}
