/* SocietyConnect UX enhancements: dropdowns, mobile tables, PWA, install prompt. */
(function () {
    'use strict';

    /* ---------------- Dropdowns (notification bell, profile menu) ---------------- */
    function closeAllDropdowns(except) {
        document.querySelectorAll('.sc-dropdown.open').forEach(function (dd) {
            if (dd !== except) {
                dd.classList.remove('open');
                var trigger = dd.querySelector('[aria-expanded]');
                if (trigger) trigger.setAttribute('aria-expanded', 'false');
            }
        });
    }

    function initDropdowns() {
        document.querySelectorAll('.sc-dropdown').forEach(function (dd) {
            var trigger = dd.querySelector('[data-sc-dropdown-toggle]');
            if (!trigger) return;
            trigger.addEventListener('click', function (event) {
                event.preventDefault();
                event.stopPropagation();
                var willOpen = !dd.classList.contains('open');
                closeAllDropdowns(dd);
                dd.classList.toggle('open', willOpen);
                trigger.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
            });
            var menu = dd.querySelector('.sc-dropdown-menu');
            if (menu) {
                menu.addEventListener('click', function (event) {
                    event.stopPropagation();
                });
            }
        });

        document.addEventListener('click', function () {
            closeAllDropdowns(null);
        });
        document.addEventListener('keydown', function (event) {
            if (event.key === 'Escape') closeAllDropdowns(null);
        });
    }

    /* ---------------- Responsive card tables: auto-label cells ---------------- */
    function initResponsiveTables() {
        document.querySelectorAll('table.custom-table').forEach(function (table) {
            var headCells = table.querySelectorAll('thead th');
            if (!headCells.length) return;
            var headers = Array.prototype.map.call(headCells, function (th) {
                return (th.textContent || '').replace(/\s+/g, ' ').trim();
            });
            table.classList.add('responsive-cards');
            table.querySelectorAll('tbody tr').forEach(function (row) {
                var cells = row.querySelectorAll('td');
                if (!cells.length) return;
                var isPlaceholder = cells.length === 1 && cells[0].hasAttribute('colspan');
                Array.prototype.forEach.call(cells, function (cell, index) {
                    if (isPlaceholder || cell.hasAttribute('colspan')) {
                        cell.setAttribute('data-label', '');
                    } else {
                        cell.setAttribute('data-label', headers[index] || '');
                    }
                });
            });
        });
    }

    /* ---------------- Copy helper ---------------- */
    window.scCopy = function (text, button) {
        function done(ok) {
            if (!button) return;
            var original = button.getAttribute('data-original-label') || button.textContent;
            button.setAttribute('data-original-label', original);
            button.textContent = ok ? 'Copied!' : 'Copy failed';
            setTimeout(function () { button.textContent = original; }, 1600);
        }
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
            return;
        }
        try {
            var area = document.createElement('textarea');
            area.value = text;
            area.style.position = 'fixed';
            area.style.opacity = '0';
            document.body.appendChild(area);
            area.select();
            var ok = document.execCommand('copy');
            document.body.removeChild(area);
            done(ok);
        } catch (err) {
            done(false);
        }
    };

    /* ---------------- PWA install prompt ---------------- */
    var deferredInstallPrompt = null;
    window.addEventListener('beforeinstallprompt', function (event) {
        event.preventDefault();
        deferredInstallPrompt = event;
        document.querySelectorAll('[data-install-app]').forEach(function (btn) {
            btn.hidden = false;
        });
    });

    window.addEventListener('appinstalled', function () {
        deferredInstallPrompt = null;
        document.querySelectorAll('[data-install-app]').forEach(function (btn) {
            btn.hidden = true;
        });
    });

    function initInstallButtons() {
        document.querySelectorAll('[data-install-app]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                if (!deferredInstallPrompt) {
                    if (window.scToast) window.scToast('Open your browser menu and choose "Install app" / "Add to Home screen".', 'info');
                    return;
                }
                deferredInstallPrompt.prompt();
                deferredInstallPrompt.userChoice.then(function () {
                    deferredInstallPrompt = null;
                });
            });
        });
    }

    /* ---------------- Service worker registration ---------------- */
    function initServiceWorker() {
        if (!('serviceWorker' in navigator)) return;
        var secure = window.location.protocol === 'https:' ||
            window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
        if (!secure) return;
        window.addEventListener('load', function () {
            navigator.serviceWorker.register('/sw.js', { scope: '/' }).catch(function () { /* non-fatal */ });
        });
    }

    /* ---------------- Flash auto-dismiss + confirm forms ---------------- */
    function initFlashAndConfirm() {
        document.querySelectorAll('.alert').forEach(function (alert) {
            if (alert.querySelector('a')) return;
            setTimeout(function () {
                if (!document.body.contains(alert)) return;
                alert.style.transition = 'opacity 0.35s ease, transform 0.35s ease';
                alert.style.opacity = '0';
                alert.style.transform = 'translateY(-8px)';
                setTimeout(function () { alert.remove(); }, 380);
            }, 9000);
        });

        document.querySelectorAll('form[data-confirm]').forEach(function (form) {
            form.addEventListener('submit', function (event) {
                if (!window.confirm(form.getAttribute('data-confirm'))) {
                    event.preventDefault();
                }
            });
        });
    }

    /* ---------------- Unread notification count polling ---------------- */
    function refreshUnreadBadge() {
        var badges = document.querySelectorAll('[data-unread-badge]');
        if (!badges.length || document.hidden) return;
        fetch('/notifications/unread-count', { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
            .then(function (response) { return response.ok ? response.json() : null; })
            .then(function (data) {
                if (!data || typeof data.count !== 'number') return;
                badges.forEach(function (badge) {
                    badge.textContent = data.count > 99 ? '99+' : String(data.count);
                    badge.hidden = data.count === 0;
                });
            })
            .catch(function () { /* offline: keep last known count */ });
    }

    function init() {
        initDropdowns();
        initResponsiveTables();
        initInstallButtons();
        initFlashAndConfirm();
        initServiceWorker();
        setInterval(refreshUnreadBadge, 60000);

        // Simple toast utility used by install button and other JS helpers.
        if (!window.scToast) {
            window.scToast = function (message, category) {
                var container = document.querySelector('.alert-container');
                if (!container) {
                    container = document.createElement('div');
                    container.className = 'alert-container';
                    document.body.appendChild(container);
                }
                var alert = document.createElement('div');
                alert.className = 'alert alert-' + (category || 'info');
                var span = document.createElement('span');
                span.textContent = message;
                alert.appendChild(span);
                container.appendChild(alert);
                setTimeout(function () { alert.remove(); }, 6000);
            };
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
