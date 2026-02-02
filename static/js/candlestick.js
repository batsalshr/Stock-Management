/**
 * candlestick.js — TradingView Lightweight Charts
 * Renders candlestick chart with EMA 5, EMA 20, volume, and buy markers.
 */

let chart = null;
let candleSeries = null;
let ema5Series = null;
let ema20Series = null;
let volumeSeries = null;
let currentRange = 'ALL';
let chartDataUrl = '';

/**
 * Initialize candlestick chart.
 * @param {string} dataUrl - API endpoint for chart data
 */
function initCandlestickChart(dataUrl) {
    chartDataUrl = dataUrl;

    const container = document.getElementById('candlestickChart');
    if (!container || typeof LightweightCharts === 'undefined') return;

    // Create chart instance
    chart = LightweightCharts.createChart(container, {
        width: container.clientWidth,
        height: 400,
        layout: {
            background: { type: 'solid', color: '#1A2035' },
            textColor: '#8892A8',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: 11,
        },
        grid: {
            vertLines: { color: '#1E2840' },
            horzLines: { color: '#1E2840' },
        },
        crosshair: {
            mode: LightweightCharts.CrosshairMode.Normal,
        },
        rightPriceScale: {
            borderColor: '#2A3452',
        },
        timeScale: {
            borderColor: '#2A3452',
            timeVisible: false,
        },
    });

    // Candlestick series
    candleSeries = chart.addCandlestickSeries({
        upColor: '#10B981',
        downColor: '#EF4444',
        borderUpColor: '#10B981',
        borderDownColor: '#EF4444',
        wickUpColor: '#10B981',
        wickDownColor: '#EF4444',
    });

    // EMA 5 line
    ema5Series = chart.addLineSeries({
        color: '#6C63FF',
        lineWidth: 1,
        title: 'EMA 5',
        crosshairMarkerVisible: false,
    });

    // EMA 20 line
    ema20Series = chart.addLineSeries({
        color: '#F59E0B',
        lineWidth: 1,
        title: 'EMA 20',
        crosshairMarkerVisible: false,
    });

    // Volume histogram
    volumeSeries = chart.addHistogramSeries({
        priceFormat: { type: 'volume' },
        priceScaleId: 'volume',
    });

    chart.priceScale('volume').applyOptions({
        scaleMargins: { top: 0.8, bottom: 0 },
    });

    // Load data
    loadChartData();

    // Handle resize
    window.addEventListener('resize', function() {
        if (chart) {
            chart.applyOptions({ width: container.clientWidth });
        }
    });

    // Range buttons
    setupRangeButtons();

    // Toggle controls
    setupToggles();
}


/**
 * Fetch and load chart data from API.
 */
function loadChartData() {
    const url = `${chartDataUrl}?range=${currentRange}`;

    fetch(url)
        .then(response => response.json())
        .then(data => {
            if (data.candles && data.candles.length > 0) {
                candleSeries.setData(data.candles);
            }
            if (data.ema5) {
                ema5Series.setData(data.ema5);
            }
            if (data.ema20) {
                ema20Series.setData(data.ema20);
            }
            if (data.volume) {
                volumeSeries.setData(data.volume);
            }
            if (data.markers && data.markers.length > 0) {
                candleSeries.setMarkers(data.markers);
            }
            chart.timeScale().fitContent();
        })
        .catch(err => {
            console.error('Chart data error:', err);
        });
}


/**
 * Setup time range buttons.
 */
function setupRangeButtons() {
    const rangeGroup = document.getElementById('chartRange');
    if (!rangeGroup) return;

    rangeGroup.querySelectorAll('button').forEach(btn => {
        btn.addEventListener('click', function() {
            // Update active state
            rangeGroup.querySelectorAll('button').forEach(b => b.classList.remove('active'));
            this.classList.add('active');

            // Reload chart data
            currentRange = this.dataset.range;
            loadChartData();
        });
    });
}


/**
 * Setup chart overlay toggles.
 */
function setupToggles() {
    const toggleEMA5 = document.getElementById('toggleEMA5');
    const toggleEMA20 = document.getElementById('toggleEMA20');
    const toggleVolume = document.getElementById('toggleVolume');
    const toggleMarkers = document.getElementById('toggleMarkers');

    if (toggleEMA5) {
        toggleEMA5.addEventListener('change', function() {
            ema5Series.applyOptions({
                visible: this.checked,
            });
        });
    }

    if (toggleEMA20) {
        toggleEMA20.addEventListener('change', function() {
            ema20Series.applyOptions({
                visible: this.checked,
            });
        });
    }

    if (toggleVolume) {
        toggleVolume.addEventListener('change', function() {
            volumeSeries.applyOptions({
                visible: this.checked,
            });
        });
    }

    if (toggleMarkers) {
        toggleMarkers.addEventListener('change', function() {
            if (this.checked) {
                loadChartData(); // Reload to show markers
            } else {
                candleSeries.setMarkers([]);
            }
        });
    }
}
