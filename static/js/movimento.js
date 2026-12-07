// Pumpo: animações curtas de interface. Tudo vira instantâneo com "reduzir movimento" ligado no aparelho.
(function () {
  const reduz = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Remove um elemento encolhendo (a pessoa vê de onde a linha saiu)
  function sumir(el, depois) {
    if (!el) return;
    if (reduz()) { el.remove(); depois && depois(); return; }
    el.style.height = el.offsetHeight + 'px';
    el.style.overflow = 'hidden';
    el.getBoundingClientRect();
    el.classList.add('mv-saindo');
    let feito = false;
    const fim = () => { if (feito) return; feito = true; el.remove(); depois && depois(); };
    el.addEventListener('transitionend', e => { if (e.target === el && e.propertyName === 'height') fim(); });
    setTimeout(fim, 400);
  }

  // Número que conta do valor antigo até o novo
  function contar(el, para, formatar = n => Math.round(n).toLocaleString('pt-BR'), ms = 320) {
    const de = el._mvValor ?? para;
    el._mvValor = para;
    cancelAnimationFrame(el._mvRaf);
    if (reduz() || de === para) { el.firstChild.nodeValue = formatar(para); return; }
    const t0 = performance.now();
    const passo = t => {
      const k = Math.min(1, (t - t0) / ms), e = 1 - Math.pow(1 - k, 3);
      el.firstChild.nodeValue = formatar(de + (para - de) * e);
      if (k < 1) el._mvRaf = requestAnimationFrame(passo);
    };
    el._mvRaf = requestAnimationFrame(passo);
  }

  // Troca de posição animada (FLIP): mede antes, move no DOM, anima a diferença
  function trocar(el, mover) {
    const irmaos = [...el.parentElement.children];
    const antes = new Map(irmaos.map(n => [n, n.getBoundingClientRect().top]));
    mover();
    if (reduz()) return;
    irmaos.forEach(n => {
      const dy = antes.get(n) - n.getBoundingClientRect().top;
      if (!dy) return;
      n.animate([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration: 220, easing: 'cubic-bezier(.16,1,.3,1)' });
    });
  }

  window.Mov = { sumir, contar, trocar, reduz };
})();
