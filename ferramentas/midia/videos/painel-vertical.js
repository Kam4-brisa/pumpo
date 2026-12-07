// Mesma história do painel em 9:16, para a landing no celular. Usa os prints do painel.
const painel = require('./painel');

module.exports = { captura: 'painel', capturar: painel.capturar, roteiro: a => painel.roteiroFmt(a, 'v') };
