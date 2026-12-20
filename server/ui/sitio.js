// Sitios web: Basecoat (ui/basecoat.css/js, shadcn en HTML, MIT) + fotos de FLUX sin letras + iconos de Lucide,
// todo sin red. Va despues de window.__FOTOS (descripcion -> data:), window.__ICONOS e iconos.js (iconoPara, svgIcono).
// <img data-foto="escena en ingles"> o <div data-foto="..."> (fondo); <i data-icono="nombre o descripcion en ingles"></i> -> SVG de Lucide.
(function () {
  // Lucide ya no trae logotipos de marcas: un icono generico en su lugar (Bonsai los pide en el pie del sitio)
  const MARCAS = { facebook: "thumbs-up", instagram: "camera", twitter: "at-sign", x: "at-sign", linkedin: "briefcase", youtube: "play", tiktok: "music",
    whatsapp: "message-circle", github: "code", pinterest: "pin", telegram: "send", spotify: "music" };
  function pon() {
    document.querySelectorAll("[data-foto]").forEach(e => { const u = (window.__FOTOS || {})[e.dataset.foto]; if (!u) return;
      if (e.tagName === "IMG") e.src = u; else { e.style.backgroundImage = `url("${u}")`; e.style.backgroundSize ||= "cover"; e.style.backgroundPosition ||= "center"; } });
    document.querySelectorAll("[data-icono]").forEach(e => {
      if (e.querySelector("svg") || typeof iconoPara !== "function") return;
      const q = e.dataset.icono.toLowerCase().trim(), n = iconoPara(MARCAS[q] || q, window.__ICONOS || {}); if (!n) return;
      e.innerHTML = svgIcono(n); const s = e.firstChild; s.setAttribute("aria-hidden", "true");
      if (!/\b(size|w|h)-/.test(e.className)) { s.style.width = s.style.height = "1.25em"; }
      e.style.display ||= "inline-flex";
    });
  }
  document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", pon) : pon();
})();
