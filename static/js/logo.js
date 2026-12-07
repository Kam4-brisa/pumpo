// Logo do profissional: reduz a imagem no navegador antes de enviar.
// Foto de celular costuma passar do limite do servidor (6 MB) ou vir em formato que ele não aceita;
// redesenhada num canvas ela vira um PNG pequeno, que sempre passa.
(function () {
  const LADO_MAX = 512;

  function lerImagem(file) {
    return new Promise((resolve, reject) => {
      const url = URL.createObjectURL(file);
      const img = new Image();
      img.onload = () => { URL.revokeObjectURL(url); resolve(img); };
      img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('Não consegui abrir essa imagem. Use um arquivo JPG ou PNG.')); };
      img.src = url;
    });
  }

  async function reduzirLogo(file) {
    if (!file) throw new Error('Escolha uma imagem.');
    if (file.type && !file.type.startsWith('image/')) throw new Error('O arquivo precisa ser uma imagem.');
    const img = await lerImagem(file);
    const escala = Math.min(1, LADO_MAX / Math.max(img.naturalWidth, img.naturalHeight));
    const w = Math.max(1, Math.round(img.naturalWidth * escala)), h = Math.max(1, Math.round(img.naturalHeight * escala));
    const canvas = document.createElement('canvas');
    canvas.width = w; canvas.height = h;
    canvas.getContext('2d').drawImage(img, 0, 0, w, h);
    return canvas.toDataURL('image/png');
  }

  // Salva só a logo (não mexe em nome, registro nem cor). Devolve o caminho salvo.
  async function enviarLogo(file) {
    const logo = await reduzirLogo(file);
    const res = await fetch('/api/org/logo', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ logo })
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(d.erro || 'Não foi possível salvar a logo.');
    return d.logo;
  }

  window.reduzirLogo = reduzirLogo;
  window.enviarLogo = enviarLogo;
})();
