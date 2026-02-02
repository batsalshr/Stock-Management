/**
 * dashboard.js — Dashboard page logic
 * Allocation donut chart (Chart.js) and table interactions.
 */

/**
 * Initialize the allocation donut chart.
 * @param {Array} data - Array of {name, symbol, value, percent, color}
 */
function initAllocationChart(data) {
    const canvas = document.getElementById('allocationChart');
    if (!canvas || !data || data.length === 0) return;

    const ctx = canvas.getContext('2d');

    new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: data.map(d => d.symbol),
            datasets: [{
                data: data.map(d => d.value),
                backgroundColor: data.map(d => d.color),
                borderWidth: 2,
                borderColor: '#1A2035',
                hoverBorderWidth: 3,
                hoverBorderColor: '#243049',
            }],
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            cutout: '65%',
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: {
                        font: { family: 'DM Sans', size: 11 },
                        color: '#8892A8',
                        padding: 12,
                        usePointStyle: true,
                        pointStyleWidth: 8,
                    },
                },
                tooltip: {
                    backgroundColor: '#1A2035',
                    borderColor: '#2A3452',
                    borderWidth: 1,
                    titleColor: '#E8ECF4',
                    bodyColor: '#8892A8',
                    callbacks: {
                        label: function(context) {
                            const item = data[context.dataIndex];
                            return `${item.symbol}: Rs.${item.value.toLocaleString()} (${item.percent.toFixed(1)}%)`;
                        },
                    },
                    titleFont: { family: 'DM Sans' },
                    bodyFont: { family: 'JetBrains Mono', size: 12 },
                },
            },
        },
    });
}
