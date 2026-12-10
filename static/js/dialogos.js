/* Diálogos propios del sistema: reemplazan alert(), confirm() y prompt() del navegador.
 *
 * Sin dependencias (usa solo las clases CSS de Bootstrap que ya cargan las pantallas), así sirve
 * también en las pantallas sueltas (tickets, informes) que no extienden de base.html.
 *
 *   alert('texto')                          -> aviso (no bloquea; el color sale del contenido)
 *   await confirmAsync('texto', {tipo, textoAceptar, textoCancelar, titulo})   -> true / false
 *   await promptAsync('texto', 'valor')     -> texto o null
 *   <form data-confirm="¿Seguro?">          -> pide confirmación antes de enviar
 *   <a|button data-confirm="¿Seguro?">      -> pide confirmación antes de actuar
 */
(function () {
    'use strict';

    function esc(t) {
        return String(t == null ? '' : t).replace(/[&<>"']/g, function (c) {
            return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
        });
    }

    function clasificar(msg) {
        var m = String(msg || '').toLowerCase();
        if (/error|no se pudo|inv[aá]lid|fall[oó]/.test(m)) return {c: 'danger', i: 'fa-exclamation-triangle', t: 'Error'};
        if (/atenci[oó]n|cuidado|ten[eé]s que|no (est[aá]|hay)|solo /.test(m)) return {c: 'warning', i: 'fa-exclamation-circle', t: 'Atención'};
        if (/listo|correctamente|[eé]xito|guardad/.test(m)) return {c: 'success', i: 'fa-check-circle', t: 'Listo'};
        return {c: 'primary', i: 'fa-info-circle', t: 'Aviso'};
    }

    function abrir(cfg) {
        return new Promise(function (resolve) {
            var fondo = document.createElement('div');
            fondo.style.cssText = 'position:fixed;inset:0;z-index:20000;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;padding:16px;';
            var campo = cfg.input
                ? '<input type="text" class="form-control mt-3" id="dlg-input" value="' + esc(cfg.valor || '') + '" autocomplete="off">' : '';
            fondo.innerHTML =
                '<div role="dialog" aria-modal="true" style="max-width:480px;width:100%;background:var(--bs-body-bg,#fff);color:var(--bs-body-color,#212529);' +
                'border-radius:.6rem;box-shadow:0 1rem 3rem rgba(0,0,0,.5);overflow:hidden;border:1px solid var(--bs-border-color,#dee2e6);">' +
                '<div class="bg-' + cfg.color + (cfg.color === 'warning' ? ' text-dark' : ' text-white') + ' px-3 py-2 fw-bold">' +
                '<i class="fas ' + cfg.icono + ' me-2"></i>' + esc(cfg.titulo) + '</div>' +
                '<div class="p-3" style="white-space:pre-line;">' + cfg.html + campo + '</div>' +
                '<div class="d-flex justify-content-end gap-2 px-3 pb-3">' +
                (cfg.cancelar ? '<button type="button" class="btn btn-secondary fw-bold" data-d="no">' + esc(cfg.cancelar) + '</button>' : '') +
                '<button type="button" class="btn btn-' + cfg.btn + ' fw-bold" data-d="si">' + esc(cfg.aceptar) + '</button></div></div>';
            document.body.appendChild(fondo);

            var input = fondo.querySelector('#dlg-input');
            var previo = document.activeElement;
            function cerrar(v) {
                document.removeEventListener('keydown', teclas, true);
                fondo.remove();
                if (previo && previo.focus) { try { previo.focus(); } catch (e) {} }
                resolve(v);
            }
            function teclas(e) {
                if (e.key === 'Escape') { e.preventDefault(); cerrar(cfg.input ? null : false); }
                if (e.key === 'Enter' && (cfg.input || !cfg.cancelar)) { e.preventDefault(); cerrar(cfg.input ? input.value : true); }
            }
            document.addEventListener('keydown', teclas, true);
            fondo.addEventListener('click', function (e) {
                var b = e.target.closest('[data-d]');
                if (b) cerrar(b.dataset.d === 'si' ? (cfg.input ? input.value : true) : (cfg.input ? null : false));
            });
            var foco = input || fondo.querySelector('[data-d="si"]');
            foco.focus();
            if (input) input.select();
        });
    }

    // ---- aviso (reemplaza alert) ----
    if (!window.__alertaPropia) {
        window.alert = function (mensaje) {
            var k = clasificar(mensaje);
            abrir({color: k.c, icono: k.i, titulo: k.t, html: esc(mensaje), aceptar: 'Aceptar', btn: k.c});
        };
    }

    // ---- confirmación (si la pantalla no tiene la suya) ----
    if (typeof window.confirmAsync !== 'function') {
        window.confirmAsync = function (mensaje, o) {
            o = o || {};
            var tipo = o.tipo || 'danger';
            var texto = String(mensaje == null ? '' : mensaje).replace(/<br\s*\/?>/gi, '\n');
            return abrir({color: tipo, icono: tipo === 'danger' ? 'fa-exclamation-triangle' : 'fa-question-circle',
                titulo: o.titulo || 'Confirmar', html: esc(texto).replace(/&lt;(\/?(b|strong))&gt;/g, '<$1>'),
                aceptar: o.textoAceptar || 'Aceptar', cancelar: o.textoCancelar || 'Cancelar', btn: tipo});
        };
    }

    // ---- pedir un texto (reemplaza prompt) ----
    window.promptAsync = function (mensaje, valor) {
        return abrir({color: 'primary', icono: 'fa-pen', titulo: 'Ingresá el dato', html: esc(mensaje),
            input: true, valor: valor, aceptar: 'Aceptar', cancelar: 'Cancelar', btn: 'primary'});
    };

    // ---- data-confirm en formularios y botones/enlaces ----
    var enCurso = false;
    document.addEventListener('submit', function (e) {
        var f = e.target;
        if (!f.matches || !f.matches('form[data-confirm]') || f.__confirmado) return;
        e.preventDefault();
        if (enCurso) return;
        enCurso = true;
        window.confirmAsync(f.dataset.confirm, {tipo: f.dataset.confirmTipo || 'danger'}).then(function (ok) {
            enCurso = false;
            if (ok) { f.__confirmado = true; (f.requestSubmit ? f.requestSubmit() : f.submit()); }
        });
    }, true);
    document.addEventListener('click', function (e) {
        var el = e.target.closest ? e.target.closest('a[data-confirm], button[data-confirm]:not([type="submit"])') : null;
        if (!el || el.__confirmado) return;
        e.preventDefault();
        window.confirmAsync(el.dataset.confirm, {tipo: el.dataset.confirmTipo || 'danger'}).then(function (ok) {
            if (!ok) return;
            el.__confirmado = true; el.click(); el.__confirmado = false;
        });
    }, true);
})();
