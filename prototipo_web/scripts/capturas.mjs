// Juega en el Chrome instalado, con mouse y con táctil, y guarda capturas en capturas/.
// Uso: npm run capturas
import { mkdirSync } from 'node:fs';
import { chromium } from 'playwright';
import { createServer } from 'vite';

const servidor = await createServer({ server: { port: 5199 }, logLevel: 'error' });
await servidor.listen();
const base = servidor.resolvedUrls.local[0];
mkdirSync('capturas', { recursive: true });
const navegador = await chromium.launch({ channel: 'chrome' });
const errores = [];

const OJO = { derecho: [500, 175], izquierdo: [780, 175] };
const HUECO = { izquierdo: [560, 622], derecho: [720, 622] };

async function jugar(nombre, opciones) {
  const contexto = await navegador.newContext(opciones);
  const pagina = await contexto.newPage();
  const cdp = await contexto.newCDPSession(pagina);
  pagina.on('pageerror', (e) => errores.push(`${nombre}: ${e.message}`));
  pagina.on('console', (m) => m.type() === 'error' && errores.push(`${nombre}: ${m.text()}`));
  await pagina.goto(`${base}?debug=1&semilla=7`);
  await pagina.waitForSelector('canvas');
  await pagina.waitForTimeout(500);

  const tactil = Boolean(opciones.hasTouch);
  const caja = await pagina.locator('canvas').boundingBox();
  const px = ([x, y]) => [caja.x + (x / 1280) * caja.width, caja.y + (y / 720) * caja.height];
  const enviar = async (tipo, punto) => {
    const [x, y] = px(punto);
    if (tactil) {
      const type = { bajar: 'touchStart', mover: 'touchMove', soltar: 'touchEnd' }[tipo];
      await cdp.send('Input.dispatchTouchEvent', { type, touchPoints: tipo === 'soltar' ? [] : [{ x, y }] });
    } else {
      await pagina.mouse.move(x, y);
      if (tipo === 'bajar') await pagina.mouse.down();
      if (tipo === 'soltar') await pagina.mouse.up();
    }
  };
  const foto = (n) => pagina.screenshot({ path: `capturas/${nombre}-${n}.png` });
  const pulsar = async (punto) => {
    await enviar('bajar', punto);
    await pagina.waitForTimeout(60);
    await enviar('soltar', punto);
    await pagina.waitForTimeout(400);
  };
  const alto = tactil ? 60 : 0; // el lente se dibuja sobre el dedo
  const arrastrar = async (de, a, fotoEn) => {
    await enviar('bajar', de);
    for (let i = 1; i <= 30; i++) {
      await enviar('mover', [de[0] + ((a[0] - de[0]) * i) / 30, de[1] + ((a[1] + alto - de[1]) * i) / 30]);
      await pagina.waitForTimeout(16);
      if (i === 15 && fotoEn) await foto(fotoEn);
    }
    await pagina.waitForTimeout(250);
    await enviar('soltar', [a[0], a[1] + alto]);
  };
  const leer = () => pagina.evaluate(() => {
    const { partida, campo } = window.contacto;
    return {
      fase: partida.fase, dia: partida.dia, toques: partida.toques, estuche: partida.estuche.contaminacion,
      lentes: campo?.lentes.map((l) => [l.lente.ojo, l.estado, l.lente.contaminacion]),
    };
  });
  const verificar = (condicion, mensaje) => { if (!condicion) errores.push(`${nombre}: ${mensaje}`); };

  await foto('1-inicio');
  await pulsar([640, 540]);
  await pagina.waitForTimeout(700);
  await foto('2-noche');
  await arrastrar(OJO.derecho, HUECO.derecho);
  await pagina.waitForTimeout(120);
  await foto('3-lado-equivocado');
  await pagina.waitForTimeout(800);
  let e = await leer();
  verificar(e.lentes[0][1] === 'reposo' && e.lentes[0][2] >= 5, `el lado equivocado no rebotó: ${JSON.stringify(e)}`);
  await arrastrar(OJO.derecho, HUECO.izquierdo, '4-arrastre');
  await arrastrar(OJO.izquierdo, HUECO.derecho);
  await pagina.waitForTimeout(1300);
  await foto('5-resumen');
  e = await leer();
  verificar(e.fase === 'resumen', `no llegó al resumen: ${JSON.stringify(e)}`);
  await pulsar([640, 570]);
  e = await leer();
  verificar(e.fase === 'noche' && e.dia === 2, `no empezó la noche 2: ${JSON.stringify(e)}`);
  await pagina.waitForTimeout(900);
  const cuadros = await pagina.evaluate(() => new Promise((listo) => {
    let n = 0;
    const t0 = performance.now();
    const contar = () => { n++; if (performance.now() - t0 > 1500) listo(Math.round(n / 1.5)); else requestAnimationFrame(contar); };
    requestAnimationFrame(contar);
  }));
  for (let i = 0; i < 5; i++) await pagina.keyboard.press('+');
  await pagina.waitForTimeout(1300);
  await foto('6-derrota');
  e = await leer();
  verificar(e.fase === 'derrota', `no llegó a la derrota: ${JSON.stringify(e)}`);
  await pulsar([640, 560]);
  await pulsar([640, 540]);
  e = await leer();
  verificar(e.fase === 'noche' && e.dia === 1 && e.estuche === 0, `no reinició limpio: ${JSON.stringify(e)}`);
  console.log(`${nombre}: recorrido terminado, ${cuadros} FPS`);
  await contexto.close();
}

try {
  await Promise.all([
    jugar('escritorio', { viewport: { width: 1440, height: 810 } }),
    jugar('celular', { viewport: { width: 844, height: 390 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }),
  ]);
} finally {
  await navegador.close();
  await servidor.close();
}
if (errores.length > 0) {
  console.error(errores.join('\n'));
  process.exit(1);
}
console.log('Sin errores.');
