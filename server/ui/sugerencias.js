(function () {
  const R = {
    es: {
      juego: [["Hazlo más difícil", "hazlo más difícil"], ["Agrega puntos y vidas", "agrégale un marcador de puntos y vidas"], ["Otros personajes", "cambia los personajes por otros"]],
      visual: [["Agrega controles", "agrégale controles para cambiar los valores"], ["¿Cómo funciona?", "explícame cómo funciona en pasos cortos"]],
      menu: [["Más platillos", "agrega más platillos al menú"], ["Otros colores", "cambia los colores del menú"]],
      espectacular: [["Otra frase", "cambia la frase del espectacular por una más llamativa"], ["Otra foto de fondo", "cambia la foto de fondo del espectacular por otra"]],
      hoja: [["Más difícil", "haz la hoja más difícil"], ["Otra versión", "haz otra versión de la hoja con preguntas distintas del mismo tema y su clave"], ["5 preguntas más", "agrega 5 preguntas más a la hoja"]],
      cartel: [["Agrega una gráfica", "agrega a la infografía una gráfica con datos"], ["Más corta", "deja la infografía en 4 tarjetas"]],
      receta: [["Precio de los ingredientes", "¿cuánto cuestan los ingredientes en el súper?"], ["Versión más saludable", "dame una versión más saludable"]],
      mensaje: [["Más formal", "hazlo más formal"], ["Más divertido", "hazlo más divertido"], ["Imagen para acompañarlo", "genera una imagen para acompañar ese mensaje"]],
      codigo: [["Explícame el código", "explícame el código paso a paso"], ["Agrega pruebas", "agrega pruebas para ese código"]],
      ley: [["Redacta un escrito", "redacta un escrito o carta formal con base en esto"], ["¿Qué documentos necesito?", "¿qué documentos o pruebas necesito reunir para hacer esto?"], ["Resumen en PDF", "hazme un PDF con el resumen de mis derechos y los pasos a seguir"]],
      largo: [["Hazlo infografía", "haz una infografía con los puntos principales de tu respuesta"], ["Resúmelo en 3 puntos", "resúmelo en 3 puntos clave"], ["Un ejemplo", "dame un ejemplo práctico"]],
      corto: [["Explícalo paso a paso", "explícalo paso a paso con un ejemplo"], ["Cuéntame más", "cuéntame más"]],
    },
    en: {
      juego: [["Make it harder", "make it harder"], ["Add score and lives", "add a score counter and lives"], ["Other characters", "change the characters"]],
      visual: [["Add controls", "add controls to change the values"], ["How does it work?", "explain how it works in short steps"]],
      menu: [["More dishes", "add more dishes to the menu"], ["Other colors", "change the colors of the menu"]],
      espectacular: [["Another headline", "change the billboard headline to a catchier one"], ["Another background photo", "change the billboard background photo"]],
      hoja: [["Harder", "make the worksheet harder"], ["Another version", "make another version of the worksheet with different questions on the same topic and its answer key"], ["5 more questions", "add 5 more questions to the worksheet"]],
      cartel: [["Add a chart", "add a chart with data to the infographic"], ["Shorter", "keep the infographic to 4 cards"]],
      receta: [["Healthier version", "give me a healthier version"], ["Shopping list", "make a shopping list for it"]],
      mensaje: [["More formal", "make it more formal"], ["Funnier", "make it funnier"], ["Image to go with it", "generate an image to go with that message"]],
      codigo: [["Explain the code", "explain the code step by step"], ["Add tests", "add tests for that code"]],
      ley: [["Draft a letter", "draft a formal letter based on this"], ["What documents do I need?", "what documents or evidence do I need to gather for this?"], ["Summary as PDF", "make a PDF summarizing my rights and next steps"]],
      largo: [["Make an infographic", "make an infographic with the key points of your answer"], ["Summarize in 3 points", "summarize it in 3 key points"], ["An example", "give me a practical example"]],
      corto: [["Explain step by step", "explain it step by step with an example"], ["Tell me more", "tell me more"]],
    },
  };
  const JUEGO = /\b(juego|jugar|jugable|game|play|disparas?|salta|saltar|nivel|marcador|score|vidas?|enemig|shoot|jump)/i;
  const RECETA = /\b(receta|ingredientes?|cocinar|preparar|guisad|horne|recipe|ingredients?|cook|bake)/i;
  const MENSAJE = /\b(mensaje|carta|poema|felicita|cumplea|dedicatoria|correo|invitaci|discurso|message|letter|poem|birthday|email|invitation|speech)/i;
  const LEY = /\b(art[ií]culo\s+\d+|ley federal|c[oó]digo (civil|penal|fiscal|de comercio)|constituci[oó]n pol[ií]tica|profeco|condusef|\blft\b)/i;
  function tipo(pregunta, texto) {
    const p = pregunta || "", t = texto || "";
    if (/class=["'][^"']*\bespectacular\b/.test(t)) return "espectacular";
    if (/class=["']hoja-trabajo/.test(t)) return "hoja";
    if (/class=["']precios/.test(t)) return "menu";
    if (/class=["'][^"']*\bcartel\b/.test(t)) return "cartel";
    if (/```(html|js|javascript)?\s*\n?\s*(<!doctype|<html|<canvas|<svg|<div)/i.test(t) || /<!doctype html/i.test(t)) return JUEGO.test(p) ? "juego" : "visual";
    if (/```\w*\n/.test(t)) return "codigo";
    if (RECETA.test(p)) return "receta";
    if (MENSAJE.test(p)) return "mensaje";
    if (LEY.test(t)) return "ley";
    return t.length > 600 ? "largo" : "corto";
  }
  function sugerencias(pregunta, texto, lang) {
    const t = (texto || "").trim();
    if (t.length < 120 || /\?\s*$/.test(t)) return [];
    return (R[lang === "en" ? "en" : "es"][tipo(pregunta, t)] || []).slice(0, 3);
  }
  const api = { sugerencias, tipo };
  if (typeof module !== "undefined") module.exports = api; else window.SUG = api;
})();
