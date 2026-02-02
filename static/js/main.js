/**
 * main.js — Global JavaScript
 * Sidebar toggle, toast auto-dismiss, table row click, alerts popup.
 */

document.addEventListener('DOMContentLoaded', function() {

    // ── Sidebar Toggle (desktop) ──────────────────────────────────────
    const sidebar = document.getElementById('sidebar');
    const sidebarToggle = document.getElementById('sidebarToggle');
    if (sidebarToggle && sidebar) {
        sidebarToggle.addEventListener('click', function() {
            sidebar.classList.toggle('collapsed');
            // Save preference
            localStorage.setItem('sidebarCollapsed', sidebar.classList.contains('collapsed'));
        });
        // Restore preference
        if (localStorage.getItem('sidebarCollapsed') === 'true') {
            sidebar.classList.add('collapsed');
        }
    }

    // ── Sidebar Toggle (mobile) ───────────────────────────────────────
    const mobileSidebarToggle = document.getElementById('sidebarToggleMobile');
    if (mobileSidebarToggle && sidebar) {
        mobileSidebarToggle.addEventListener('click', function() {
            sidebar.classList.toggle('show');
        });
        // Close sidebar when clicking outside
        document.addEventListener('click', function(e) {
            if (sidebar.classList.contains('show') &&
                !sidebar.contains(e.target) &&
                !mobileSidebarToggle.contains(e.target)) {
                sidebar.classList.remove('show');
            }
        });
    }

    // ── Toast Auto-dismiss ────────────────────────────────────────────
    document.querySelectorAll('.toast.show').forEach(function(toastEl) {
        const toast = new bootstrap.Toast(toastEl, { delay: 4000 });
        toast.show();
    });

    // ── Table Row Click → Navigate ────────────────────────────────────
    document.querySelectorAll('tr[data-href]').forEach(function(row) {
        row.addEventListener('click', function(e) {
            // Don't navigate if clicking dropdown or button
            if (e.target.closest('.dropdown') || e.target.closest('button') || e.target.closest('a')) {
                return;
            }
            window.location.href = this.dataset.href;
        });
    });

    // ── Alerts Popup (show on page load if exists) ────────────────────
    const alertsPopup = document.getElementById('alertsPopup');
    if (alertsPopup) {
        // Only show once per session
        const dismissed = sessionStorage.getItem('alertsDismissed');
        if (!dismissed) {
            const modal = new bootstrap.Modal(alertsPopup);
            modal.show();
            alertsPopup.addEventListener('hidden.bs.modal', function() {
                sessionStorage.setItem('alertsDismissed', 'true');
            });
        }
    }

    // ── Tooltips (Bootstrap) ──────────────────────────────────────────
    const tooltips = document.querySelectorAll('[title]');
    tooltips.forEach(function(el) {
        new bootstrap.Tooltip(el, { trigger: 'hover', placement: 'top' });
    });
});
