---
name: pagina-web
description: Crear, cambiar o probar una página web o aplicación en HTML, CSS y JavaScript: formularios, listas, filtros, juegos, tableros.
license: Apache-2.0
---
**Al escribirla**
- Un solo archivo, sin bibliotecas de internet, salvo que pidan otra cosa. Usa los `id`, clases y textos exactos del pedido.
- Guarda los datos en un solo lugar (una lista con un `id` por elemento) y dibuja todo desde ahí con una función. Cambiar es: tocar los datos, guardar, dibujar.
- `const` y `let`, nunca `var`: con `var` dentro de un ciclo, todos los botones terminan actuando sobre el último. Cada botón busca su elemento por `id`, no por su lugar en la lista: con un filtro puesto, el lugar cambia.
- Lo que escribe la persona va con `textContent`, nunca con `innerHTML`.
- `preventDefault()` al enviar el formulario. Quita los espacios antes de ver si está vacío. Revisa los números con `Number.isFinite` y con el límite pedido.
- `localStorage` puede traer algo que no se entiende: léelo con `try`.
- Que se vea bien: texto de 16 px o más, buen contraste, una `label` por campo, y que quepa en un teléfono (`<meta name="viewport" content="width=device-width">`, `max-width`, nada de anchos fijos).

**Al probarla**, con la herramienta pagina si la tienes. Cada vez abre el archivo como está ahora y con `localStorage` vacío: no hay datos ni versiones de antes. Escribe esto con tus casos en `prueba.js` y pon `prueba.js` en «prueba»: si un renglón de la prueba está mal, corrige solo ese con editar, sin escribirla otra vez. No se detiene en la primera falla:

    const mal = [], $ = s => document.querySelector(s), todos = s => [...document.querySelectorAll(s)];
    const igual = (que, hay, debe) => { if (JSON.stringify(hay) !== JSON.stringify(debe)) mal.push(`${que}: hay ${JSON.stringify(hay)}, debe ${JSON.stringify(debe)}`); };
    const pon = (s, v) => { $(s).value = v; for (const e of ["input", "change"]) $(s).dispatchEvent(new Event(e, {bubbles: true})); };
    const envia = s => $(s).requestSubmit();
    pon("#nombre", "uno"); envia("#formulario");
    pon("#nombre", "dos"); envia("#formulario");
    igual("agrega", todos("#lista li").length, 2);
    todos("#lista .quitar")[0].click();
    igual("quita justo ese", $("#lista").textContent.includes("dos"), true);
    if (mal.length) throw new Error(mal.join("\n"));

En «al_recargar», igual con `recarga.js`: las tres primeras líneas y lo que debe seguir ahí. Al terminar borra los dos. Prueba cada renglón del pedido: el caso bueno, cada dato malo, quitar el primero y el de en medio, quitar con un filtro puesto, y un texto como `<b>x</b>`. Si algo falla, primero decide si está mal la página o la prueba. Con todo bien, termina.
