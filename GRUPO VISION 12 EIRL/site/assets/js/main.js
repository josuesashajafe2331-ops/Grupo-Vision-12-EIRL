// ============================================
// 1. INICIALIZAR ANIMACIONES AOS
// ============================================
if (window.AOS) {
    AOS.init({
        duration: 800,
        easing: 'ease-out-cubic',
        once: true,
        offset: 80,
        disable: window.matchMedia('(prefers-reduced-motion: reduce)').matches
    });
}

// ============================================
// 2. EFECTO NAVBAR AL HACER SCROLL
// ============================================
const navbar = document.getElementById('mainNavbar');

if (navbar) {
    window.addEventListener('scroll', () => {
        if (window.scrollY > 50) {
            navbar.classList.add('scrolled');
        } else {
            navbar.classList.remove('scrolled');
        }
    });
}

// ============================================
// 3. CERRAR MENÚ MÓVIL AL HACER CLIC
// ============================================
const navLinks = document.querySelectorAll('#navMenuLinks .nav-link');
const menuToggle = document.getElementById('navbarNav');

if (menuToggle) {
    const bsCollapse = new bootstrap.Collapse(menuToggle, { toggle: false });
    
    navLinks.forEach(link => {
        link.addEventListener('click', () => {
            if (menuToggle.classList.contains('show')) {
                bsCollapse.hide();
            }
        });
    });
}

// ============================================
// 4. RESALTAR ENLACE ACTIVO (SOLUCIÓN DEFINITIVA PARA BFCACHE)
// ============================================
const currentPage = window.location.pathname.split('/').pop() || 'index.html';

function updateActiveLink() {
    const navbarHeight = navbar ? navbar.offsetHeight : 80;
    let currentSection = '';

    // 1. Detectar en qué sección estamos (solo si hay secciones)
    const sections = document.querySelectorAll('section[id]');
    if (sections.length > 0) {
        sections.forEach(section => {
            // Restamos la altura del navbar + 50px de margen de seguridad
            const sectionTop = section.offsetTop - navbarHeight - 50;
            if (window.scrollY >= sectionTop) {
                currentSection = section.getAttribute('id');
            }
        });
    }

    // 2. Aplicar la clase 'active'
    navLinks.forEach(link => {
        link.classList.remove('active');
        const href = link.getAttribute('href') || '';

        // CASO A: Estamos en una página externa (blog.html, contacto.html)
        if (!href.startsWith('#')) {
            if (href === currentPage || (currentPage === '' && href === 'index.html')) {
                link.classList.add('active');
            }
        } 
        // CASO B: Estamos en index.html navegando por secciones
        else if (currentPage === 'index.html' || currentPage === '') {
            // Si coincide con la sección detectada
            if (href === '#' + currentSection) {
                link.classList.add('active');
            }
            // FORZAR "Inicio" si estamos muy arriba en la página (scroll menor a 50px)
            if (window.scrollY < 50 && href === '#inicio') {
                link.classList.add('active');
            }
        }
    });
}

// 3. Ejecutar la función en los momentos CLAVE
if (currentPage === 'index.html' || currentPage === '') {
    // Al hacer scroll normal
    window.addEventListener('scroll', updateActiveLink);
    
    // Al cargar la página (con un pequeño retraso para que el navegador restaure el scroll si viene del botón "Atrás")
    window.addEventListener('load', () => {
        setTimeout(updateActiveLink, 150);
    });
    
    // Cuando el navegador "descongela" la página desde la caché (Botón Atrás)
    window.addEventListener('pageshow', (event) => {
        setTimeout(updateActiveLink, 150);
    });

    // Ejecutar inmediatamente por si acaso
    setTimeout(updateActiveLink, 150);
} else {
    // Si estamos en blog.html o contacto.html, solo marcamos ese enlace
    setTimeout(updateActiveLink, 150);
}

// ============================================
// 5. SMOOTH SCROLL PARA ANCLAS (#) - BLINDADO
// ============================================
document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', function(e) {
        const targetId = this.getAttribute('href');
        
        // 🛡️ BLINDAJE: Ignorar enlaces vacíos, o elementos que son controles de Bootstrap (pestañas, modales, dropdowns)
        if (targetId === '#' || targetId.length <= 1 || this.hasAttribute('data-bs-toggle') || this.getAttribute('role') === 'tab') {
            return; // No hacer nada, dejar que Bootstrap maneje el clic
        }
        
        const targetElement = document.querySelector(targetId);
        if (targetElement) {
            e.preventDefault();
            const navbarHeight = navbar ? navbar.offsetHeight : 80;
            const targetPosition = targetElement.getBoundingClientRect().top + window.pageYOffset - navbarHeight;
            
            window.scrollTo({ 
                top: targetPosition, 
                behavior: 'smooth' 
            });
        }
    });
});

// ============================================
// 6. FORMULARIO DE CONTACTO CON FORMSPREE
// ============================================
const contactForm = document.getElementById('contactForm');

if (contactForm) {
    contactForm.addEventListener('submit', async function(e) {
        e.preventDefault();
        const btn = this.querySelector('button[type="submit"]');
        const originalText = btn.innerHTML;
        const feedback = document.getElementById('formFeedback');
        
        btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Enviando...';
        btn.disabled = true;
        btn.style.opacity = '0.7';

        try {
            const response = await fetch(this.action, {
                method: 'POST',
                body: new FormData(this),
                headers: { 'Accept': 'application/json' }
            });

            const data = await response.json().catch(() => ({}));
            if (feedback) feedback.textContent = '';

            if (response.ok && data.ok) {
                if (feedback) { feedback.className = 'form-feedback ok'; feedback.textContent = 'Gracias, recibimos tu mensaje. Te responderemos pronto.'; }
                btn.innerHTML = '<i class="fas fa-check me-2"></i>¡Mensaje Enviado!';
                btn.style.background = '#28a745';
                btn.style.borderColor = '#28a745';
                btn.style.color = '#ffffff';
                this.reset();
                if (data.token && window.gvChat) window.gvChat.abrir(data.token);
                setTimeout(() => {
                    btn.innerHTML = originalText;
                    btn.disabled = false;
                    btn.style.opacity = '1';
                    btn.style.background = '';
                    btn.style.borderColor = '';
                    btn.style.color = '';
                }, 3000);
            } else { throw new Error(data.error || 'Error'); }
        } catch (error) {
            if (feedback) { feedback.className = 'form-feedback err'; feedback.textContent = (error.message && error.message !== 'Error') ? error.message : 'No se pudo enviar. Inténtalo de nuevo.'; }
            btn.innerHTML = '<i class="fas fa-exclamation-triangle me-2"></i>Error al enviar';
            btn.style.background = '#dc3545';
            btn.style.borderColor = '#dc3545';
            btn.style.color = '#ffffff';
            setTimeout(() => {
                btn.innerHTML = originalText;
                btn.disabled = false;
                btn.style.opacity = '1';
                btn.style.background = '';
                btn.style.borderColor = '';
                btn.style.color = '';
            }, 3000);
        }
    });
}
// ============================================
// 6b. CHAT CON EL STAFF (se abre al enviar el formulario de contacto)
//     La conversación se guarda en el navegador: si la persona cierra la página
//     o el chat sin querer, ve "Volver al chat" y la retoma donde estaba.
// ============================================
(function () {
    const box = document.getElementById('gvChat');
    if (!box) return;
    const form = document.getElementById('contactForm');
    const log = document.getElementById('gvChatLog');
    const chatForm = document.getElementById('gvChatForm');
    const txt = document.getElementById('gvChatTxt');
    const err = document.getElementById('gvChatErr');
    const resume = document.getElementById('gvChatResume');
    const KEY = 'gv12_chat';        // token de la conversación (persiste al cerrar la página)
    const OPEN = 'gv12_chat_open';  // chat abierto en esta pestaña (sobrevive a recargar)
    let token = null, ultimo = 0, timer = null;

    const guardado = () => { try { return localStorage.getItem(KEY); } catch (e) { return null; } };
    const hora = ts => {
        const d = new Date(ts + 'Z');
        return isNaN(d) ? '' : d.toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit', timeZone: 'America/Lima' });
    };
    const pintar = m => {
        if (m.id <= ultimo) return;
        ultimo = m.id;
        const d = document.createElement('div');
        d.className = 'gv-msg ' + (m.autor === 'cliente' ? 'gv-msg-me' : 'gv-msg-them');
        d.appendChild(document.createTextNode(m.texto));
        const s = document.createElement('small');
        s.textContent = m.autor === 'cliente' ? hora(m.ts) : (m.autor === 'staff' && m.staff ? m.staff : 'Grupo Vision 12') + ' · ' + hora(m.ts);
        d.appendChild(s);
        log.appendChild(d);
        log.scrollTop = log.scrollHeight;
    };
    const traer = async () => {
        if (!token) return;
        try {
            const r = await fetch('/api/chat/' + encodeURIComponent(token) + '?desde=' + ultimo, { cache: 'no-store' });
            if (r.status === 404) return olvidar();   // la conversación ya no existe
            const j = await r.json();
            (j.mensajes || []).forEach(pintar);
        } catch (e) { /* sin conexión: se reintenta en el siguiente ciclo */ }
    };
    function abrir(t) {
        token = t; ultimo = 0; log.textContent = ''; err.textContent = '';
        try { localStorage.setItem(KEY, t); sessionStorage.setItem(OPEN, '1'); } catch (e) {}
        if (form) form.hidden = true;
        if (resume) resume.hidden = true;
        box.hidden = false;
        traer();
        clearInterval(timer);
        timer = setInterval(() => { if (!document.hidden) traer(); }, 3000);
        setTimeout(() => txt.focus(), 50);
    }
    // "Cerrar chat": oculta el chat pero NO borra la conversación; se puede retomar.
    function cerrar() {
        clearInterval(timer);
        token = null;
        try { sessionStorage.removeItem(OPEN); } catch (e) {}
        box.hidden = true;
        if (form) form.hidden = false;
        mostrarVolver();
    }
    function olvidar() {
        clearInterval(timer);
        token = null;
        try { localStorage.removeItem(KEY); sessionStorage.removeItem(OPEN); } catch (e) {}
        box.hidden = true;
        if (form) form.hidden = false;
        if (resume) resume.hidden = true;
    }
    // Muestra "Volver al chat" solo si la conversación guardada sigue existiendo.
    async function mostrarVolver() {
        const t = guardado();
        if (!t || !resume) return;
        try {
            const r = await fetch('/api/chat/' + encodeURIComponent(t) + '?desde=2147483647', { cache: 'no-store' });
            if (r.status === 404) { try { localStorage.removeItem(KEY); } catch (e) {} return; }
        } catch (e) { /* sin conexión: igual se ofrece volver */ }
        if (!box.hidden) return;
        resume.hidden = false;
    }
    const enviar = async texto => {
        texto = texto.trim();
        if (!texto || !token) return;
        err.textContent = '';
        try {
            const r = await fetch('/api/chat/' + encodeURIComponent(token), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ texto })
            });
            const j = await r.json().catch(() => ({}));
            if (!r.ok || !j.ok) throw new Error(j.error || 'No se pudo enviar.');
            txt.value = '';
            traer();
        } catch (e) { err.textContent = e.message || 'No se pudo enviar. Inténtalo de nuevo.'; }
    };

    chatForm.addEventListener('submit', e => { e.preventDefault(); enviar(txt.value); });
    document.getElementById('gvChatChips').addEventListener('click', e => {
        const b = e.target.closest('button[data-t]');
        if (b) enviar(b.dataset.t);
    });
    document.getElementById('gvChatClose').addEventListener('click', cerrar);
    // "Finalizar chat": cierra la conversación por completo (no queda "Volver al chat").
    const fin = document.getElementById('gvChatEnd');
    if (fin) fin.addEventListener('click', () => {
        if (confirm('¿Finalizar el chat? Se cerrará por completo y no podrás volver a esta conversación.')) olvidar();
    });
    const rb = document.getElementById('gvChatResumeBtn');
    if (rb) rb.addEventListener('click', () => { const t = guardado(); if (t) abrir(t); });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) traer(); });
    window.gvChat = { abrir, cerrar };

    // Al cargar: si el chat estaba abierto en esta pestaña (o se llegó desde "Volver al chat"), se reabre;
    // si no, se ofrece "Volver al chat".
    const t0 = guardado();
    if (t0) {
        let abierto = false;
        try { abierto = sessionStorage.getItem(OPEN) === '1' || location.hash === '#chat'; } catch (e) {}
        if (abierto) abrir(t0); else mostrarVolver();
    }
})();

// Botón flotante "Volver al chat" en las demás páginas del sitio
(function () {
    if (document.getElementById('gvChat')) return;
    let t = null;
    try { t = localStorage.getItem('gv12_chat'); } catch (e) {}
    if (!t) return;
    fetch('/api/chat/' + encodeURIComponent(t) + '?desde=2147483647', { cache: 'no-store' }).then(r => {
        if (r.status === 404) { try { localStorage.removeItem('gv12_chat'); } catch (e) {} return; }
        const a = document.createElement('a');
        a.className = 'gv-chat-pill';
        a.href = 'contacto.html#chat';
        a.textContent = 'Volver al chat';
        document.body.appendChild(a);
    }).catch(() => {});
})();

// ============================================
// 7. SESIÓN: Ingresar / "Administración ▾" (personal) / "Cerrar sesión" (usuario sin permisos)
// ============================================
(function () {
    const li = document.getElementById('navSesion');
    if (!li) return;

    function cerrarSesion(csrf) {
        const f = document.createElement('form');
        f.method = 'post';
        f.action = '/logout';
        const i = document.createElement('input');
        i.type = 'hidden'; i.name = 'csrf_token'; i.value = csrf;
        f.appendChild(i);
        document.body.appendChild(f);
        f.submit();
    }

    fetch('/api/sesion', { cache: 'no-store', credentials: 'same-origin' })
        .then(r => r.json())
        .then(j => {
            if (!j || !j.logged) return;

            if (!j.panel) {
                // Usuario sin permisos: solo "Cerrar sesión"
                li.innerHTML = '<a class="nav-link nav-login" id="navAuth" href="#"><i class="fas fa-sign-out-alt me-2"></i>Cerrar sesión</a>';
                li.querySelector('a').addEventListener('click', e => { e.preventDefault(); cerrarSesion(j.csrf); });
                return;
            }

            // Administrador / staff: botón "Administración ▾" con menú desplegable
            li.innerHTML =
                '<div class="sesion-dd">' +
                  '<button type="button" class="sesion-btn" id="sesionBtn" aria-haspopup="true" aria-expanded="false">Administración <i class="fas fa-caret-down"></i></button>' +
                  '<div class="sesion-menu" id="sesionMenu" role="menu" hidden>' +
                    '<span class="sesion-email"></span>' +
                    '<hr>' +
                    '<a href="/admin" role="menuitem">Panel de administración</a>' +
                    '<button type="button" role="menuitem" id="sesionSalir">Cerrar sesión</button>' +
                  '</div>' +
                '</div>';
            li.querySelector('.sesion-email').textContent = j.email || '';
            const btn = document.getElementById('sesionBtn');
            const menu = document.getElementById('sesionMenu');
            const abrir = v => { menu.hidden = !v; btn.setAttribute('aria-expanded', String(v)); };
            btn.addEventListener('click', e => { e.stopPropagation(); abrir(menu.hidden); });
            document.addEventListener('click', e => { if (!li.contains(e.target)) abrir(false); });
            document.addEventListener('keydown', e => { if (e.key === 'Escape') abrir(false); });
            document.getElementById('sesionSalir').addEventListener('click', () => cerrarSesion(j.csrf));
        })
        .catch(() => { /* sin conexión: se deja "Ingresar" */ });
})();

// ============================================
// 8. FLECHITA junto al Brochure: ocultar / mostrar los enlaces del menú (por defecto se ven)
// ============================================
(function () {
    const btn = document.getElementById('toggleMenu');
    const links = document.getElementById('navMenuLinks');
    if (!btn || !links) return;
    const icon = btn.querySelector('i');
    btn.addEventListener('click', () => {
        const ocultar = !links.classList.contains('menu-oculto');
        links.classList.toggle('menu-oculto', ocultar);
        const nav = document.getElementById('mainNavbar');
        if (nav) nav.classList.toggle('nav-cerrado', ocultar);
        const dd = document.getElementById('sesionMenu');
        if (ocultar && dd) dd.hidden = true;
        btn.setAttribute('aria-expanded', String(!ocultar));
        const t = ocultar ? 'Abrir menú' : 'Cerrar menú';
        btn.setAttribute('aria-label', t);
        btn.title = t;
        icon.className = 'fas ' + (ocultar ? 'fa-chevron-down' : 'fa-chevron-up');
    });
})();

// ============================================
// 9. IMÁGENES CON RESPALDO (data-fallback) Y AÑO DEL COPYRIGHT
// ============================================
(function () {
    function aplicar(img) {
        const fb = img.dataset.fallback;
        if (fb && !img.dataset.fbDone) { img.dataset.fbDone = '1'; img.src = fb; }
    }
    document.addEventListener('error', e => {
        if (e.target && e.target.tagName === 'IMG') aplicar(e.target);
    }, true);
    // imágenes que ya fallaron antes de que este script cargara
    document.querySelectorAll('img[data-fallback]').forEach(img => {
        if (img.complete && img.naturalWidth === 0) aplicar(img);
    });
    document.querySelectorAll('[data-year]').forEach(el => { el.textContent = new Date().getFullYear(); });
})();

// ============================================
// 10. INICIO: PROPIEDADES EN VENTA (las agrega el administrador) + BUSCADOR
// ============================================
(function () {
    const grid = document.getElementById('propiedadesGrid');
    if (!grid) return;

    const esc = str => {
        const d = document.createElement('div');
        d.textContent = str == null ? '' : String(str);
        return d.innerHTML;
    };
    const ESTADOS = ['DISPONIBLE', 'EN CONSTRUCCIÓN', 'PROPIEDAD DIRECTO', 'VENDIDO', 'EN VENTA', 'RESERVADO'];
    const TIPOS = ['Campo', 'Playa', 'Ciudad', 'Casa', 'Departamento', 'Terreno', 'Local comercial'];
    // icono que se muestra en una esquina de la foto según el tipo de propiedad
    const ICONOS = {
        'Campo': 'fa-seedling', 'Playa': 'fa-umbrella-beach', 'Ciudad': 'fa-city', 'Casa': 'fa-house',
        'Departamento': 'fa-building', 'Terreno': 'fa-vector-square', 'Local comercial': 'fa-store'
    };
    const ESTADO_CLASE = {
        'DISPONIBLE': 'st-disponible', 'EN CONSTRUCCIÓN': 'st-construccion', 'PROPIEDAD DIRECTO': 'st-directo',
        'VENDIDO': 'st-vendido', 'EN VENTA': 'st-venta', 'RESERVADO': 'st-reservado'
    };
    const norm = t => (t || '').toString().toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim();
    const VACIO = grid.innerHTML;

    const fEstado = document.getElementById('fEstado');
    const fUbic = document.getElementById('fUbicacion');
    const fTipo = document.getElementById('fTipo');
    const fTexto = document.getElementById('fTexto');
    const form = document.getElementById('propFiltro');
    let todas = [];

    function opciones(sel, valores) {
        if (!sel) return;
        const primera = sel.options[0];
        sel.innerHTML = '';
        sel.appendChild(primera);
        valores.forEach(v => { const o = document.createElement('option'); o.value = v; o.textContent = v; sel.appendChild(o); });
    }

    function tarjeta(p) {
        const tipo = p.tipo || '';
        const icono = ICONOS[tipo];
        const chips = [tipo, p.distancia].filter(Boolean).map(c => `<span class="project-chip">${esc(c)}</span>`).join('');
        return `
            <div class="col-lg-4 col-md-6">
                <div class="project-card">
                    <div class="project-image">
                        <span class="project-status ${ESTADO_CLASE[p.estado] || ''}">${esc(p.estado)}</span>
                        <img src="${esc(p.imagen)}" alt="${esc(p.nombre)}" loading="lazy" data-fallback="https://images.unsplash.com/photo-1560518883-ce09059eeffa?w=600&q=70">
                        ${icono ? `<span class="project-type-icon ${ESTADO_CLASE[p.estado] || ''}" title="${esc(tipo)}"><i class="fas ${icono}"></i></span>` : ''}
                    </div>
                    <div class="project-content">
                        <h3>${esc(p.nombre)}</h3>
                        <div class="project-location"><i class="fas fa-map-marker-alt"></i> ${esc(p.ubicacion)}</div>
                        ${chips ? `<div class="project-chips">${chips}</div>` : ''}
                        ${p.telefono ? `<div class="project-phone"><i class="fas fa-phone-alt"></i> <a href="tel:${esc(p.telefono.replace(/[^0-9+]/g, ''))}">${esc(p.telefono)}</a></div>` : ''}
                        <p>${esc(p.descripcion)}</p>
                    </div>
                </div>
            </div>`;
    }

    function pintar() {
        if (!todas.length) { grid.innerHTML = VACIO; return; }
        const est = fEstado ? fEstado.value : '';
        const ub = fUbic ? fUbic.value : '';
        const tp = fTipo ? fTipo.value : '';
        const tx = norm(fTexto ? fTexto.value : '');
        const lista = todas.filter(p =>
            (!est || p.estado === est) &&
            (!ub || p.ubicacion === ub) &&
            (!tp || p.tipo === tp) &&
            (!tx || norm(p.nombre).includes(tx) || norm(p.ubicacion).includes(tx)));
        grid.innerHTML = lista.length ? lista.map(tarjeta).join('') : `
            <div class="col-12"><div class="empty-properties">
                <i class="fas fa-search fa-2x text-gold mb-3"></i>
                <h5>No encontramos propiedades con esos filtros</h5>
                <p class="text-muted mb-0">Prueba con otra búsqueda o pulsa «Limpiar».</p>
            </div></div>`;
    }

    opciones(fEstado, ESTADOS);
    opciones(fTipo, TIPOS);

    if (form) {
        form.addEventListener('submit', e => { e.preventDefault(); pintar(); });
        form.addEventListener('reset', () => setTimeout(pintar, 0));
        [fEstado, fUbic, fTipo].forEach(el => el && el.addEventListener('change', pintar));
        if (fTexto) fTexto.addEventListener('input', pintar);
    }

    fetch('/api/propiedades')
        .then(r => r.ok ? r.json() : null)
        .then(data => {
            if (!data || !data.propiedades || data.propiedades.length === 0) return;
            todas = data.propiedades;
            opciones(fUbic, [...new Set(todas.map(p => p.ubicacion).filter(Boolean))].sort((a, b) => a.localeCompare(b, 'es')));
            pintar();
        })
        .catch(() => {});
})();

// ============================================
// 10b. CONTACTO: "Proyecto de interés" con las propiedades publicadas (n/a si no hay)
// ============================================
(function () {
    const sel = document.getElementById('proyecto');
    if (!sel) return;
    fetch('/api/propiedades')
        .then(r => r.ok ? r.json() : null)
        .then(data => {
            const props = (data && data.propiedades) || [];
            if (!props.length) return;
            sel.innerHTML = '<option value="">Selecciona un proyecto</option>';
            props.forEach(p => {
                const o = document.createElement('option');
                o.value = p.nombre;
                o.textContent = p.nombre;
                sel.appendChild(o);
            });
            sel.disabled = false;
        })
        .catch(() => {});
})();

// ============================================
// 11. CONTACTO: el formulario exige sesión iniciada; carga el mensaje de ?mensaje=
// ============================================
(function () {
    const form = document.getElementById('contactForm');
    if (!form) return;
    const fieldset = document.getElementById('contactFieldset');
    const aviso = document.getElementById('loginRequeridoAviso');
    const emailInput = document.getElementById('email');
    const msgField = document.getElementById('mensaje');
    const nombreField = document.getElementById('nombre');
    const chatTxt = document.getElementById('gvChatTxt');
    const chatBox = document.getElementById('gvChat');
    const box = document.getElementById('chatContactoBox');
    const msgParam = new URLSearchParams(window.location.search).get('mensaje');

    function aplicarMensaje() {
        if (!msgParam) return;
        if (box) box.scrollIntoView({ behavior: 'smooth', block: 'center' });
        if (chatBox && !chatBox.hidden && chatTxt) {
            chatTxt.value = msgParam;
            if (fieldset && !fieldset.disabled) chatTxt.focus();
        } else if (msgField) {
            msgField.value = msgParam;
            if (fieldset && !fieldset.disabled) (nombreField && !nombreField.value ? nombreField : msgField).focus();
        }
    }
    function bloquear() {
        if (fieldset) fieldset.disabled = true;
        if (aviso) aviso.classList.remove('d-none');
    }
    function habilitar(email) {
        if (fieldset) fieldset.disabled = false;
        if (aviso) aviso.classList.add('d-none');
        if (emailInput && email && !emailInput.value) emailInput.value = email;
        aplicarMensaje();
    }

    if (document.body.classList.contains('libro-page')) { habilitar(); return; }

    fetch('/api/sesion', { credentials: 'same-origin', cache: 'no-store' })
        .then(r => r.ok ? r.json() : null)
        .then(s => (s && s.logged) ? habilitar(s.email) : bloquear())
        .catch(bloquear);

    form.addEventListener('submit', e => {
        if (fieldset && fieldset.disabled) { e.preventDefault(); bloquear(); }
    });
})();

// ============================================
// 12. BLOG: PREGUNTAS FRECUENTES (acordeón)
// ============================================
document.querySelectorAll('.faq-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        const panel = document.getElementById(btn.getAttribute('data-faq'));
        if (!panel) return;
        const abierto = btn.getAttribute('aria-expanded') === 'true';
        btn.setAttribute('aria-expanded', String(!abierto));
        panel.hidden = abierto;
    });
});

// ============================================
// 13. BLOQUEO DE LETRAS Y CARACTERES ESPECIALES EN CAMPOS NUMÉRICOS (TELÉFONO)
// ============================================
document.querySelectorAll('input[type="tel"], input[inputmode="numeric"]').forEach(inp => {
    inp.addEventListener('input', () => {
        const limpio = inp.value.replace(/\D+/g, '');
        if (inp.value !== limpio) inp.value = limpio;
    });
    inp.addEventListener('keydown', e => {
        if (e.ctrlKey || e.metaKey || e.altKey) return;
        if (e.key.length === 1 && !/^[0-9]$/.test(e.key)) {
            e.preventDefault();
        }
    });
});
