import { Template, frac, m } from './generator';

/** Signed constant term: "+3" or "-3". */
const sg = (n: number): string => (n < 0 ? `${n}` : `+${n}`);
/** Coefficient written before a variable: 1 and -1 drop the digit. */
const co = (n: number): string => (n === 1 ? '' : n === -1 ? '-' : `${n}`);
/** The binomial ax+b. */
const lin = (a: number, b: number): string => `${co(a)}x${b === 0 ? '' : sg(b)}`;
/** The equation ax+by=c. */
const eq = (a: number, b: number, c: number): string => `${co(a)}x${b < 0 ? '-' : '+'}${co(Math.abs(b))}y=${c}`;
/** The term n·v with its sign, or nothing when n is 0. */
const term = (n: number, v: string): string => (n === 0 ? '' : `${n < 0 ? '-' : '+'}${Math.abs(n) === 1 ? '' : Math.abs(n)}${v}`);
const num = (n: number): string => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
/** A quantity p/q with its unit: plain when q divides p, otherwise a LaTeX fraction. */
const amt = (p: number, q: number, unit: string): string => (p % q === 0 ? `${num(p / q)} ${unit}` : `${m(frac(p, q))} ${unit}`);

/** "1 cuaderno" / "3 cuadernos". */
const pl = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`;

// Each wrong option applies one error of data/es/borradores/catalog.borrador.json to the drawn numbers.
export const TEMPLATES: Template[] = [
  // ---------- Potencias y raíces ----------
  {
    id: 'pot-potencia-de-potencia',
    topic: 'Potencias y raíces',
    build(rand) {
      const p = rand.int(2, 4);
      const q = rand.int(2, 3);
      const k = rand.int(1, 3);
      const e = p * q + k;
      return {
        stem: `Calcula ${m(`(2^{${p}})^{${q}}\\cdot 2^{${k}}`)}.`,
        correct: m(`${2 ** e}`),
        solution: `En una potencia de una potencia se multiplican los exponentes: ${m(`2^{${p * q}}\\cdot 2^{${k}}`)}. Al multiplicar potencias de igual base se suman: ${m(`2^{${e}}=${2 ** e}`)}.`,
        wrong: [
          { text: m(`${2 ** (p + q + k)}`), error: 'E002' },
          { text: m(`${2 ** (p * q * k)}`), error: 'E003' },
          { text: m(`${2 * e}`), error: 'E001' },
        ],
      };
    },
  },
  {
    id: 'pot-raiz-suma',
    topic: 'Potencias y raíces',
    build(rand) {
      const [a, b, c] = rand.pick<number[]>([[3, 4, 5], [4, 3, 5], [5, 12, 13], [12, 5, 13], [6, 8, 10], [8, 6, 10], [8, 15, 17], [15, 8, 17], [9, 12, 15], [12, 9, 15]]);
      return {
        stem: `Calcula ${m(`\\sqrt{${a}^2+${b}^2}`)}.`,
        correct: m(`${c}`),
        solution: `Primero se suma el radicando: ${m(`${a * a}+${b * b}=${c * c}`)}. Luego ${m(`\\sqrt{${c * c}}=${c}`)}.`,
        wrong: [
          { text: m(`${a + b}`), error: 'E010' },
          { text: m(frac(a * a + b * b, 2)), error: 'E009' },
          { text: m(`${a * a + b * b}`), error: null },
        ],
      };
    },
  },
  {
    id: 'pot-signo-y-cero',
    topic: 'Potencias y raíces',
    build(rand) {
      const n = rand.pick([2, 4]);
      const a = rand.int(2, 4);
      const b = rand.int(2, 9);
      return {
        stem: `Calcula ${m(`-${a}^{${n}}+${b}^{0}`)}.`,
        correct: m(`${1 - a ** n}`),
        solution: `El exponente afecta solo a ${a}, y el signo menos queda fuera: ${m(`-${a ** n}`)}. Además ${m(`${b}^0=1`)}, así que el resultado es ${m(`${1 - a ** n}`)}.`,
        wrong: [
          { text: m(`${a ** n + 1}`), error: 'E007' },
          { text: m(`${-(a ** n)}`), error: 'E006' },
          { text: m(`${1 - a * n}`), error: 'E001' },
        ],
      };
    },
  },
  // ---------- Álgebra ----------
  {
    id: 'alg-reducir-parentesis',
    topic: 'Álgebra',
    build(rand) {
      const p = rand.int(2, 5);
      const q = rand.int(1, 5);
      const r = rand.int(1, p - 1);
      const s = rand.int(1, 6);
      return {
        stem: `Reduce ${m(`${p}(x+${q})-(${co(r)}x-${s})`)}.`,
        correct: m(lin(p - r, p * q + s)),
        solution: `Se distribuye ${p} y se cambia el signo de cada término del paréntesis: ${m(`${p}x+${p * q}-${co(r)}x+${s}`)}. Al reducir queda ${m(lin(p - r, p * q + s))}.`,
        wrong: [
          { text: m(lin(p - r, q + s)), error: 'E013' },
          { text: m(lin(p - r, p * q - s)), error: 'E014' },
          { text: m(`${co(p - r + p * q + s)}x`), error: 'E015' },
        ],
      };
    },
  },
  {
    id: 'alg-factorizar-diferencia',
    topic: 'Álgebra',
    build(rand) {
      const k = rand.int(2, 5);
      const a = rand.int(2, 5);
      return {
        stem: `Factoriza ${m(`${k}x^2-${k * a * a}`)}.`,
        correct: m(`${k}(x-${a})(x+${a})`),
        solution: `Se extrae el factor común ${k}: ${m(`${k}(x^2-${a * a})`)}. Luego ${m(`x^2-${a * a}`)} es una diferencia de cuadrados: ${m(`${k}(x-${a})(x+${a})`)}.`,
        wrong: [
          { text: m(`${k}(x-${a})^2`), error: 'E019' },
          { text: m(`${k}(x^2-${k * a * a})`), error: 'E020' },
          { text: m(`${k}(x^2+${a * a})`), error: null },
        ],
      };
    },
  },
  {
    id: 'alg-monomios',
    topic: 'Álgebra',
    build(rand) {
      const a = rand.int(2, 4);
      const b = rand.int(2, 4);
      const c = rand.int(1, 4);
      const d = rand.int(1, 4);
      return {
        stem: `Reduce ${m(`${a}x^2\\cdot ${b}x^3+${c}x^3+${d}x^3`)}.`,
        correct: m(`${a * b}x^5+${c + d}x^3`),
        solution: `Al multiplicar monomios se multiplican los coeficientes y se suman los exponentes: ${m(`${a * b}x^5`)}. Los términos ${m(`${c}x^3`)} y ${m(`${d}x^3`)} son semejantes y se suman: ${m(`${c + d}x^3`)}.`,
        wrong: [
          { text: m(`${a * b}x^6+${c + d}x^3`), error: 'E017' },
          { text: m(`${a * b}x^5+${c + d}x^6`), error: 'E016' },
          { text: m(`${a * b + c + d}x^5`), error: 'E015' },
        ],
      };
    },
  },
  {
    id: 'alg-productos-notables',
    topic: 'Álgebra',
    build(rand) {
      const a = rand.int(2, 9);
      return {
        stem: `Reduce ${m(`(x+${a})^2-(x+${a})(x-${a})`)}.`,
        correct: m(lin(2 * a, 2 * a * a)),
        solution: `Se tiene ${m(`(x+${a})^2=x^2+${2 * a}x+${a * a}`)} y ${m(`(x+${a})(x-${a})=x^2-${a * a}`)}. Al restar queda ${m(lin(2 * a, 2 * a * a))}.`,
        wrong: [
          { text: m(`${2 * a * a}`), error: 'E012' },
          { text: m(`${4 * a}x`), error: 'E022' },
          { text: m(`${2 * a}x`), error: 'E021' },
        ],
      };
    },
  },
  // ---------- Proporcionalidad ----------
  {
    id: 'prop-directa-precio',
    topic: 'Proporcionalidad',
    build(rand) {
      const a = rand.int(2, 4);
      const b = a + rand.int(2, 6);
      const p = 100 * rand.int(2, 9);
      const cost = a * p;
      return {
        stem: `${a} kg de arroz cuestan ${amt(cost, 1, 'pesos')}. Si el precio es proporcional al peso, ¿cuánto cuestan ${b} kg?`,
        correct: amt(b * p, 1, 'pesos'),
        solution: `Cada kilo cuesta ${amt(cost, a, 'pesos')}, así que ${b} kg cuestan ${amt(b * p, 1, 'pesos')}.`,
        wrong: [
          { text: amt(cost + b - a, 1, 'pesos'), error: 'E023' },
          { text: amt(cost * a, b, 'pesos'), error: 'E025' },
          { text: amt(cost, 1, 'pesos'), error: 'E030' },
        ],
      };
    },
  },
  {
    id: 'prop-inversa-obreros',
    topic: 'Proporcionalidad',
    build(rand) {
      const k = rand.pick([2, 3, 4]);
      const f = rand.pick([2, 3]);
      const q = rand.int(2, 6) + k * (f - 1);
      const days = f * q;
      const crew = k * f;
      return {
        stem: `${k} obreros demoran ${days} días en terminar una obra. Si trabajan ${crew} obreros al mismo ritmo, ¿cuántos días demoran?`,
        correct: amt(q, 1, 'días'),
        solution: `Más obreros demoran menos días: el producto es constante, ${m(`${k}\\cdot ${days}=${crew}\\cdot x`)}, así que ${m(`x=${q}`)}.`,
        wrong: [
          { text: amt(days * crew, k, 'días'), error: 'E024' },
          { text: amt(days, k * crew, 'días'), error: 'E028' },
          { text: amt(days - (crew - k), 1, 'días'), error: 'E029' },
        ],
      };
    },
  },
  {
    id: 'prop-descuentos-sucesivos',
    topic: 'Proporcionalidad',
    build(rand) {
      const p = rand.pick([10, 20, 30, 40, 50]);
      const q = rand.pick([10, 20, 30, 40, 50]);
      const left = ((100 - p) * (100 - q)) / 100;
      const total = 100 - left;
      const pct = (latex: string) => m(`${latex}\\%`);
      return {
        stem: `Una tienda rebaja un producto ${p} % y, después, rebaja el precio ya rebajado otro ${q} %. ¿Qué porcentaje del precio original se descontó en total?`,
        correct: pct(`${total}`),
        solution: `Tras los dos descuentos se paga ${m(`${100 - p}\\%\\cdot ${100 - q}\\%=${left}\\%`)} del precio original, es decir, se descontó ${m(`${total}\\%`)}.`,
        wrong: [
          { text: pct(`${p + q}`), error: 'E032' },
          { text: pct(frac(100 * total, left)), error: 'E031' },
          { text: pct(frac(p + q, 2)), error: null },
        ],
      };
    },
  },
  {
    id: 'prop-directa-tabla',
    topic: 'Proporcionalidad',
    build(rand) {
      const a = rand.int(2, 5);
      const u = rand.int(2, 6);
      const t = rand.int(2, 6);
      const b = a * u;
      const c = a * t;
      return {
        stem: `Una máquina produce ${b} piezas en ${a} minutos. A ese ritmo, ¿cuántas piezas produce en ${c} minutos?`,
        correct: amt(u * c, 1, 'piezas'),
        solution: `Es proporcionalidad directa: ${m(`\\frac{${a}}{${b}}=\\frac{${c}}{x}`)}, de donde ${m(`x=${u * c}`)}.`,
        wrong: [
          { text: amt(a * c, b, 'piezas'), error: 'E026' },
          { text: amt(b * a, c, 'piezas'), error: 'E025' },
          { text: amt(b + c - a, 1, 'piezas'), error: 'E023' },
        ],
      };
    },
  },
  // ---------- Ecuaciones e inecuaciones ----------
  {
    id: 'ec-lineal',
    topic: 'Ecuaciones e inecuaciones',
    build(rand) {
      const a = rand.int(2, 9);
      const x = rand.int(2, 12);
      const b = rand.int(2, 20);
      const c = a * x + b;
      return {
        stem: `Resuelve ${m(`${a}x+${b}=${c}`)}.`,
        correct: m(`x=${x}`),
        solution: `Se resta ${b} a ambos lados: ${m(`${a}x=${c - b}`)}. Luego se divide por ${a}: ${m(`x=${x}`)}.`,
        wrong: [
          { text: m(`x=${frac(c + b, a)}`), error: 'E033' },
          { text: m(`x=${c - b - a}`), error: 'E034' },
          { text: m(`x=${frac(c - a * b, a)}`), error: 'E035' },
        ],
      };
    },
  },
  {
    id: 'ec-fraccion-negativa',
    topic: 'Ecuaciones e inecuaciones',
    build(rand) {
      const d = rand.int(2, 5);
      const c = rand.int(1, 6);
      const t = rand.int(1, 6);
      const b = c + t;
      return {
        stem: `Resuelve ${m(`-\\frac{x}{${d}}+${b}=${c}`)}.`,
        correct: m(`x=${d * t}`),
        solution: `Se resta ${b}: ${m(`-\\frac{x}{${d}}=${-t}`)}. Se multiplica por ${-d}: ${m(`x=${d * t}`)}.`,
        wrong: [
          { text: m(`x=${-d * t}`), error: 'E037' },
          { text: m(`x=${-d * (b + c)}`), error: 'E033' },
          { text: m(`x=${b - c * d}`), error: 'E036' },
        ],
      };
    },
  },
  {
    id: 'ineq-coeficiente-negativo',
    topic: 'Ecuaciones e inecuaciones',
    build(rand) {
      const a = rand.int(2, 5);
      const t = rand.int(-3, 5);
      const b = rand.int(1, 9);
      const c = b - a * t;
      return {
        stem: `Resuelve ${m(`-${a}x+${b}>${c}`)}.`,
        correct: m(`x<${t}`),
        solution: `Se resta ${b}: ${m(`-${a}x>${c - b}`)}. Al dividir por ${-a}, el sentido de la desigualdad se invierte: ${m(`x<${t}`)}.`,
        wrong: [
          { text: m(`x>${t}`), error: 'E038' },
          { text: m(`x=${t}`), error: 'E040' },
          { text: m(`x\\leq ${t}`), error: 'E041' },
        ],
      };
    },
  },
  {
    id: 'ineq-traducir',
    topic: 'Ecuaciones e inecuaciones',
    build(rand) {
      const atLeast = rand.int(0, 1) === 1;
      const n = rand.int(3, 9) * 10;
      const x = m('x');
      return {
        stem: atLeast
          ? `Para aprobar una prueba se exigen al menos ${n} puntos. Si ${x} es el puntaje de un estudiante que aprueba, ¿qué condición cumple ${x}?`
          : `Un ascensor soporta a lo más ${n} kg. Si ${x} es el peso que lleva, ¿qué condición cumple ${x}?`,
        correct: m(`x${atLeast ? '\\geq' : '\\leq'} ${n}`),
        solution: atLeast
          ? `«Al menos ${n}» incluye el ${n} y todo lo mayor: ${m(`x\\geq ${n}`)}.`
          : `«A lo más ${n}» incluye el ${n} y todo lo menor: ${m(`x\\leq ${n}`)}.`,
        wrong: [
          { text: m(`x${atLeast ? '\\leq' : '\\geq'} ${n}`), error: 'E042' },
          { text: m(`x${atLeast ? '>' : '<'} ${n}`), error: 'E041' },
          { text: m(`x=${n}`), error: 'E040' },
        ],
      };
    },
  },
  {
    id: 'ineq-suma',
    topic: 'Ecuaciones e inecuaciones',
    build(rand) {
      const b = rand.int(2, 9);
      const c = rand.int(1, 9);
      return {
        stem: `Resuelve ${m(`x-${b}>${c}`)}.`,
        correct: m(`x>${b + c}`),
        solution: `Se suma ${b} a ambos lados; sumar no cambia el sentido de la desigualdad: ${m(`x>${b + c}`)}.`,
        wrong: [
          { text: m(`x<${b + c}`), error: 'E039' },
          { text: m(`x>${c - b}`), error: 'E033' },
          { text: m(`x\\geq ${b + c}`), error: 'E041' },
        ],
      };
    },
  },
  // ---------- Sistemas de ecuaciones ----------
  {
    id: 'sis-resolver',
    topic: 'Sistemas de ecuaciones',
    build(rand) {
      let a1, b1, a2, b2, x0, y0;
      do {
        a1 = rand.int(1, 4);
        b1 = rand.int(1, 4);
        a2 = rand.int(1, 4);
        b2 = rand.pick([-3, -2, -1, 1, 2, 3]);
        x0 = rand.int(1, 6);
        y0 = rand.int(1, 6);
      } while (a1 * b2 === a2 * b1 || x0 === y0);
      const pair = (x: number, y: number) => m(`x=${x},\\ y=${y}`);
      return {
        stem: `Resuelve el sistema ${m(eq(a1, b1, a1 * x0 + b1 * y0))} y ${m(eq(a2, b2, a2 * x0 + b2 * y0))}.`,
        correct: pair(x0, y0),
        solution: `Al resolver por eliminación o sustitución se obtiene ${m(`x=${x0}`)} e ${m(`y=${y0}`)}, y este par cumple las dos ecuaciones.`,
        wrong: [
          { text: pair(y0, x0), error: 'E050' },
          { text: m(`x=${x0}`), error: 'E048' },
          { text: pair(x0 + b1, y0 - a1), error: 'E049' },
        ],
      };
    },
  },
  {
    id: 'sis-precios',
    topic: 'Sistemas de ecuaciones',
    build(rand) {
      let a, b, d, e, c, l;
      do {
        a = rand.int(1, 4);
        b = rand.int(1, 4);
        d = rand.int(1, 4);
        e = rand.int(1, 4);
        c = 100 * rand.int(3, 9);
        l = 100 * rand.int(2, 8);
      } while (a * e === b * d || b * e === a * d || a + d === 0 || c === l);
      const t1 = a * c + b * l;
      const t2 = d * c + e * l;
      return {
        stem: `${pl(a, 'cuaderno')} y ${pl(b, 'lápiz', 'lápices')} cuestan ${amt(t1, 1, 'pesos')}; ${pl(d, 'cuaderno')} y ${pl(e, 'lápiz', 'lápices')} cuestan ${amt(t2, 1, 'pesos')}. ¿Cuánto cuesta un cuaderno?`,
        correct: amt(c, 1, 'pesos'),
        solution: `Con ${m('x')} el precio del cuaderno y ${m('y')} el del lápiz: ${m(eq(a, b, t1))} y ${m(eq(d, e, t2))}. Al resolver, ${m(`x=${c}`)} e ${m(`y=${l}`)}.`,
        wrong: [
          { text: amt(l, 1, 'pesos'), error: 'E050' },
          { text: amt(t1 * e - a * t2, b * e - a * d, 'pesos'), error: 'E052' },
          { text: amt(t1 + t2, a + d, 'pesos'), error: 'E044' },
        ],
      };
    },
  },
  {
    id: 'sis-vehiculos',
    topic: 'Sistemas de ecuaciones',
    build(rand) {
      const cars = rand.int(3, 9);
      const bikes = rand.int(2, 9);
      return {
        stem: `En un estacionamiento hay ${cars + bikes} vehículos entre autos (4 ruedas) y motos (2 ruedas), con un total de ${4 * cars + 2 * bikes} ruedas. ¿Cuántos autos y cuántas motos hay?`,
        correct: `${cars} autos y ${bikes} motos`,
        solution: `Con ${m('a')} autos y ${m('b')} motos: ${m(`a+b=${cars + bikes}`)} y ${m(`4a+2b=${4 * cars + 2 * bikes}`)}. Al resolver, ${m(`a=${cars}`)} y ${m(`b=${bikes}`)}.`,
        wrong: [
          { text: `${bikes} autos y ${cars} motos`, error: 'E052' },
          { text: `${cars} autos`, error: 'E048' },
          { text: `${cars + 1} autos y ${bikes - 1} motos`, error: 'E049' },
        ],
      };
    },
  },
  // ---------- Función lineal y afín ----------
  {
    id: 'lin-pendiente-puntos',
    topic: 'Función lineal y afín',
    build(rand) {
      const s = rand.pick([-4, -3, -2, 2, 3, 4, 5]);
      const n = rand.int(1, 6) * rand.pick([1, -1]);
      const x1 = rand.int(1, 3);
      const x2 = x1 + rand.int(1, 3);
      const y1 = s * x1 + n;
      const y2 = s * x2 + n;
      return {
        stem: `¿Cuál es la pendiente de la recta que pasa por los puntos ${m(`(${x1},${y1})`)} y ${m(`(${x2},${y2})`)}?`,
        correct: m(`${s}`),
        solution: `La pendiente es la variación de y dividida por la variación de x: ${m(`\\frac{${y2}-(${y1})}{${x2}-${x1}}=${s}`)}.`,
        wrong: [
          { text: m(frac(x2 - x1, y2 - y1)), error: 'E054' },
          { text: m(frac(y2 - y1, x1 - x2)), error: 'E055' },
          { text: m(frac(y2, x2)), error: 'E056' },
        ],
      };
    },
  },
  {
    id: 'lin-modelo-llenado',
    topic: 'Función lineal y afín',
    build(rand) {
      const fixed = 5 * rand.int(2, 8);
      const rate = rand.int(2, 6);
      const k = rand.int(3, 12);
      const total = fixed + rate * k;
      return {
        stem: `Un estanque tiene ${fixed} litros y se llena a ${rate} litros por minuto. ¿Después de cuántos minutos tendrá ${total} litros?`,
        correct: amt(k, 1, 'minutos'),
        solution: `La cantidad de agua es ${m(`${rate}t+${fixed}`)}. Se resuelve ${m(`${rate}t+${fixed}=${total}`)}: ${m(`t=${k}`)}.`,
        wrong: [
          { text: amt(fixed + rate * total, 1, 'minutos'), error: 'E060' },
          { text: amt(total - rate, fixed, 'minutos'), error: 'E061' },
          { text: amt(total, fixed + rate, 'minutos'), error: 'E057' },
        ],
      };
    },
  },
  {
    id: 'lin-corte-eje-x',
    topic: 'Función lineal y afín',
    build(rand) {
      const s = rand.pick([-4, -3, -2, 2, 3, 4]);
      const u = rand.int(1, 4) * rand.pick([1, -1]);
      const n = -s * u;
      return {
        stem: `¿En qué punto la recta ${m(`y=${lin(s, n)}`)} corta al eje X?`,
        correct: m(`(${u},0)`),
        solution: `En el eje X se cumple ${m('y=0')}: ${m(`${lin(s, n)}=0`)}, luego ${m(`x=${u}`)}.`,
        wrong: [
          { text: m(`(${n},0)`), error: 'E058' },
          { text: m(`(0,${u})`), error: 'E062' },
          { text: m(`(${frac(-s, n)},0)`), error: 'E053' },
        ],
      };
    },
  },
  // ---------- Función cuadrática ----------
  {
    id: 'cuad-vertice-extremo',
    topic: 'Función cuadrática',
    build(rand) {
      const a = rand.pick([-2, -1, 1, 2]);
      const h = rand.int(1, 3) * rand.pick([1, -1]);
      const k = rand.int(1, 6) * rand.pick([1, -1]);
      const b = -2 * a * h;
      const c = a * h * h + k;
      const f = (x: number) => a * x * x + b * x + c;
      return {
        stem: `¿Cuál es el valor ${a > 0 ? 'mínimo' : 'máximo'} de la función ${m(`f(x)=${co(a)}x^2${sg(b)}x${c === 0 ? '' : sg(c)}`)}?`,
        correct: m(`${k}`),
        solution: `La abscisa del vértice es ${m(`x=-\\frac{b}{2a}=${h}`)} y el valor ${a > 0 ? 'mínimo' : 'máximo'} es ${m(`f(${h})=${k}`)}.`,
        wrong: [
          { text: m(`${h}`), error: 'E067' },
          { text: m(`${c}`), error: 'E066' },
          { text: m(`${f(-h)}`), error: 'E065' },
        ],
      };
    },
  },
  {
    id: 'cuad-x-cuadrado',
    topic: 'Función cuadrática',
    build(rand) {
      const s = rand.int(2, 9);
      return {
        stem: `Resuelve ${m(`x^2=${s * s}`)}.`,
        correct: m(`x=\\pm ${s}`),
        solution: `Se extrae la raíz cuadrada y se consideran los dos signos: ${m(`x=\\pm ${s}`)}.`,
        wrong: [
          { text: m(`x=${s}`), error: 'E068' },
          { text: m(`x=${frac(s * s, 2)}`), error: 'E069' },
          { text: m(`x=${s * s}`), error: null },
        ],
      };
    },
  },
  {
    id: 'cuad-formula-general',
    topic: 'Función cuadrática',
    build(rand) {
      let a, u, v, b, c, disc, bad;
      do {
        a = rand.int(1, 2);
        u = rand.int(1, 4) * rand.pick([1, -1]);
        v = rand.int(1, 4) * rand.pick([1, -1]);
        b = -a * (u + v);
        c = a * u * v;
        disc = a * a * (v - u) * (v - u);
        bad = b * b + 4 * a * c;
      } while (u >= v || bad <= 0);
      const roots = (x: string, y: string) => m(`x=${x},\\ x=${y}`);
      return {
        stem: `Resuelve ${m(`${co(a)}x^2${term(b, 'x')}${sg(c)}=0`)} con la fórmula general.`,
        correct: roots(`${u}`, `${v}`),
        solution: `El discriminante es ${m(`\\Delta=(${b})^2-4\\cdot ${a}\\cdot (${c})=${disc}`)}, luego ${m(`x=\\frac{${-b}\\pm ${a * (v - u)}}{${2 * a}}`)}, es decir ${m(`x=${u}`)} y ${m(`x=${v}`)}.`,
        wrong: [
          { text: m(`x=\\frac{${-b === 0 ? '' : -b}\\pm\\sqrt{${bad}}}{${2 * a}}`), error: 'E072' },
          { text: roots(frac(-2 * b - (v - u), 2), frac(-2 * b + (v - u), 2)), error: 'E073' },
          { text: roots(`${-v}`, `${-u}`), error: 'E065' },
        ],
      };
    },
  },
];
