/**
 * alerts.js — Alerts & reminders page logic
 * Currently handles UI toggles. Placeholder for future
 * email/cron notification integration.
 */

document.addEventListener('DOMContentLoaded', function() {

    // Daily reminder toggle — save to localStorage
    const dailyReminder = document.getElementById('dailyReminder');
    if (dailyReminder) {
        // Restore saved state
        const saved = localStorage.getItem('dailyReminderEnabled');
        if (saved !== null) {
            dailyReminder.checked = saved === 'true';
        }

        dailyReminder.addEventListener('change', function() {
            localStorage.setItem('dailyReminderEnabled', this.checked);
        });
    }
});
