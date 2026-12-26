"use strict";

//
// calcula.js — Evaluador de expresiones aritméticas para Node (sin dependencias).
//
// - Sin eval, sin Function, sin exec: todo se resuelve con un parser
//   recursivo-descente sobre los tokens. La única entrada controlada por
//   el usuario es `texto`, y como nunca se interpreta como código, no hay
//   hueco de ejecución.
// - Los nombres de variables se buscan con hasOwnProperty y una lista de
//   nombres reservados (toString, constructor, __proto__), de modo que ni un
//   objeto con el prototype hackeado ni una propiedad propia pueden pasar por
//   "variable existente".
//
// Precedencia (de menor a mayor): + -   |   * / %   |   ^   |   - (unario)   |   ( )
//   - ^ agrupa a la derecha:  2^3^2 = 512
//   - ^ va antes que el signo: -2^2 = -4, pero 2^-1 = 0.5
//

// Nombres que nunca pueden ser variables existentes, aunque aparezcan en el
// objeto `variables` (propiedad propia o heredada).
const NOMBRES_RESERVADOS = new Set(["toString", "constructor", "__proto__"]);

// Funciones disponibles. name -> { fn, minArgs, maxArgs }
// Se construye sobre Object.create(null) para que nombres como
// "constructor", "toString" o "__proto__" no caigan al prototype chain.
const FUNCIONES = Object.create(null);
FUNCIONES.min = { fn: Math.min, minArgs: 1, maxArgs: Infinity };
FUNCIONES.max = { fn: Math.max, minArgs: 1, maxArgs: Infinity };
FUNCIONES.abs = { fn: Math.abs, minArgs: 1, maxArgs: 1 };
FUNCIONES.raiz = { fn: Math.sqrt, minArgs: 1, maxArgs: 1 };

function tokenizar(texto) {
  const tokens = [];
  const n = texto.length;
  let i = 0;
  while (i < n) {
    const c = texto[i];
    // Espacios: se ignoran.
    if (c === " " || c === "\t" || c === "\n" || c === "\r") {
      i++;
    } else if (/^[0-9]$/.test(c) || c === ".") {
      const start = i;
      let hasDot = false;
      while (i < n) {
        const ch = texto[i];
        if (/^[0-9]$/.test(ch)) {
          i++;
        } else if (ch === "." && !hasDot) {
          hasDot = true;
          i++;
        } else {
          break;
        }
      }
      const raw = texto.slice(start, i);
      if (!/^[0-9]+$/.test(raw.replace(".", ""))) {
        // Un "." sin dígitos, o un número mal formado.
        throw new Error("símbolo inesperado en posición " + (start + 1));
      }
      tokens.push({ type: "number", value: parseFloat(raw), pos: start + 1 });
    } else if (/^[A-Za-z_]$/.test(c)) {
      const start = i;
      while (i < n && /^[A-Za-z0-9_]$/.test(texto[i])) i++;
      tokens.push({ type: "ident", value: texto.slice(start, i), pos: start + 1 });
    } else if (
      c === "+" ||
      c === "-" ||
      c === "*" ||
      c === "/" ||
      c === "%" ||
      c === "^" ||
      c === "(" ||
      c === ")" ||
      c === ","
    ) {
      tokens.push({ type: c, value: c, pos: i + 1 });
      i++;
    } else {
      throw new Error("símbolo inesperado en posición " + (i + 1));
    }
  }
  return tokens;
}

function calcula(texto, variables = {}) {
  if (typeof texto !== "string") {
    throw new Error("texto debe ser una cadena");
  }
  if (variables == null) variables = {};

  const tokens = tokenizar(texto);
  const n = tokens.length;
  let idx = 0;

  function peek() {
    return idx < n ? tokens[idx] : null;
  }
  function next() {
    const t = tokens[idx];
    idx++;
    return t;
  }

  function buscarVariable(nombre, pos) {
    if (NOMBRES_RESERVADOS.has(nombre)) {
      throw new Error("variable no existe en posición " + pos);
    }
    if (Object.prototype.hasOwnProperty.call(variables, nombre)) {
      return variables[nombre];
    }
    throw new Error("variable no existe en posición " + pos);
  }

  function llamada(nombre, pos) {
    const t = peek();
    if (!t || t.type !== "(") {
      throw new Error("símbolo inesperado en posición " + (t ? t.pos : texto.length + 1));
    }
    next();
    const args = [];
    if (peek() && peek().type !== ")") {
      args.push(parseTerm());
      while (peek() && peek().type === ",") {
        next();
        args.push(parseTerm());
      }
    }
    const u = peek();
    if (!u || u.type !== ")") {
      if (!u) {
        throw new Error("paréntesis sin cerrar en posición " + (texto.length + 1));
      }
      throw new Error("símbolo inesperado en posición " + u.pos);
    }
    next();
    const f = Object.prototype.hasOwnProperty.call(FUNCIONES, nombre) ? FUNCIONES[nombre] : null;
    if (!f) {
      throw new Error("función no existe en posición " + pos);
    }
    if (args.length < f.minArgs || args.length > f.maxArgs) {
      throw new Error(
        "función " + nombre + " requiere " + f.minArgs + (f.maxArgs === Infinity ? "+ argumentos" : " argumento") + " en posición " + pos
      );
    }
    return f.fn(...args);
  }

  function parseExpression() {
    let v = parseTerm();
    while (peek() && (peek().type === "+" || peek().type === "-")) {
      const op = next().type;
      const r = parseTerm();
      v = op === "+" ? v + r : v - r;
    }
    return v;
  }

  function parseTerm() {
    let v = parsePower();
    while (peek() && (peek().type === "*" || peek().type === "/" || peek().type === "%")) {
      const opTok = next();
      const r = parsePower();
      if (opTok.type === "*") {
        v = v * r;
      } else if (opTok.type === "/") {
        if (r === 0) throw new Error("división entre cero en posición " + opTok.pos);
        v = v / r;
      } else {
        if (r === 0) throw new Error("división entre cero en posición " + opTok.pos);
        v = v % r;
      }
    }
    return v;
  }

  function parsePower() {
    const base = parseUnary();
    if (peek() && peek().type === "^") {
      next();
      const exp = parsePower(); // recursión: ^ agrupa a la derecha
      return Math.pow(base, exp);
    }
    return base;
  }

  function parseUnary() {
    const t = peek();
    if (t && t.type === "-") {
      next();
      return -parsePower(); // el signo va después de ^: -2^2 = -(2^2)
    }
    return parsePrimary();
  }

  function parsePrimary() {
    const t = peek();
    if (!t) {
      throw new Error("símbolo inesperado en posición " + (texto.length + 1));
    }
    if (t.type === "number") {
      next();
      return t.value;
    }
    if (t.type === "ident") {
      next();
      if (peek() && peek().type === "(") {
        return llamada(t.value, t.pos);
      }
      return buscarVariable(t.value, t.pos);
    }
    if (t.type === "(") {
      next();
      const v = parseExpression();
      const u = peek();
      if (!u || u.type !== ")") {
        if (!u) {
          throw new Error("paréntesis sin cerrar en posición " + (texto.length + 1));
        }
        throw new Error("símbolo inesperado en posición " + u.pos);
      }
      next();
      return v;
    }
    throw new Error("símbolo inesperado en posición " + t.pos);
  }

  const resultado = parseExpression();
  if (idx < n) {
    throw new Error("símbolo inesperado en posición " + tokens[idx].pos);
  }
  return resultado;
}

module.exports = calcula;
module.exports.calcula = calcula;
