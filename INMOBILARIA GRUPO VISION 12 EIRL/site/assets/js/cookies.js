(function () {
    const leer = () => (document.cookie.match(/(?:^|; )gv12_consent=(\w+)/) || [])[1];
    const mapas = document.querySelectorAll('iframe[data-consent-src]');
    const css = document.createElement('style');
    css.textContent = '.gv-ck{position:fixed;left:12px;right:12px;bottom:12px;z-index:3000;max-width:680px;margin:auto;background:#0B132B;color:#fff;border:1px solid #C5A059;border-radius:8px;padding:16px;font-size:.7rem}' +
        '.gv-ck a,.legal-links a,.legal-links button{color:inherit;text-decoration:underline}.gv-ck div{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}' +
        '.gv-ck button{flex:1;padding:8px;border:1px solid #C5A059;background:#C5A059;color:#0B132B;font-weight:700;border-radius:4px}' +
        '.legal-links{display:flex;gap:14px;flex-wrap:wrap;justify-content:center;font-size:.75rem}.legal-links button{background:none;border:0}' +
        '.gv-mapa{padding:16px;text-align:center;font-size:.75rem}';
    document.head.appendChild(css);

    function aplicar() {
        const ok = leer() === 'todas';
        mapas.forEach(m => {
            if (ok) m.src = m.dataset.consentSrc; else m.removeAttribute('src');
            m.hidden = !ok;
            let aviso = m.parentNode.querySelector('.gv-mapa');
            if (!aviso) {
                aviso = document.createElement('p');
                aviso.className = 'gv-mapa';
                aviso.textContent = 'Para ver el mapa, acepta las cookies de Google en “Configurar cookies”.';
                m.parentNode.appendChild(aviso);
            }
            aviso.hidden = ok;
        });
    }
    function banner() {
        if (document.querySelector('.gv-ck')) return;
        const b = document.createElement('section');
        b.className = 'gv-ck';
        b.setAttribute('aria-label', 'Aviso de cookies');
        b.innerHTML = 'Usamos cookies necesarias para que el sitio funcione. Con tu permiso, mostramos Google Maps, que instala sus propias cookies. <a href="/cookies">Política de cookies</a>' +
            '<div><button type="button" data-v="necesarias">Solo las necesarias</button><button type="button" data-v="todas">Aceptar todas</button></div>';
        b.addEventListener('click', e => {
            const v = e.target.dataset.v;
            if (!v) return;
            document.cookie = 'gv12_consent=' + v + '; Max-Age=15552000; Path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');
            b.remove();
            aplicar();
        });
        document.body.appendChild(b);
    }
    document.querySelectorAll('[data-cookies]').forEach(x => x.addEventListener('click', banner));
    aplicar();
    if (!leer()) banner();
})();
