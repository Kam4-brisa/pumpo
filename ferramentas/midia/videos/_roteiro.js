// Ajudantes para montar roteiros: tamanho da vista do painel em cada formato e câmera que enquadra um retângulo.
const VISTA = { h: { pw: 1080, ph: 872 }, v: { pw: 968, ph: 1094 } };

// câmera [x, y, zoom] que mostra o retângulo [x, y, w, h] do print inteiro na vista, com folga
function focar(fmt, plate, r, folga = 1.12, max = 4) {
  const { pw, ph } = VISTA[fmt];
  const escala = Math.min(pw / (r[2] * folga), ph / (r[3] * folga));
  const z = Math.min(max, escala * plate.w / pw);
  return [r[0] + r[2] / 2, r[1] + r[3] / 2, z];
}

// retângulo que cobre todos
function uniao(...rs) {
  const x0 = Math.min(...rs.map(r => r[0])), y0 = Math.min(...rs.map(r => r[1]));
  const x1 = Math.max(...rs.map(r => r[0] + r[2])), y1 = Math.max(...rs.map(r => r[1] + r[3]));
  return [x0, y0, x1 - x0, y1 - y0];
}

const centro = r => [r[0] + r[2] / 2, r[1] + r[3] / 2];
const kf = (t, cam) => [t, ...cam];

module.exports = { VISTA, focar, uniao, centro, kf };
