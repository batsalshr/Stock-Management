/**
 * forms.js — Form interactions
 * Auto-calculate total cost, toggle purchase section for Watchlist,
 * live WACC preview.
 */

document.addEventListener('DOMContentLoaded', function() {

    // ── Auto-calculate Total Cost (Add Stock page) ────────────────────
    const qtyField = document.querySelector('[name="quantity"]');
    const priceField = document.querySelector('[name="buy_price"]');
    const feeField = document.querySelector('[name="broker_fee"]');

    function updateCostPreview() {
        const qty = parseFloat(qtyField?.value) || 0;
        const price = parseFloat(priceField?.value) || 0;
        const fee = parseFloat(feeField?.value) || 0;

        const totalCost = qty * price;
        const totalWithFee = totalCost + fee;
        const effectivePerShare = qty > 0 ? totalWithFee / qty : 0;

        const previewTotal = document.getElementById('previewTotalCost');
        const previewEffective = document.getElementById('previewEffective');
        const previewWithFee = document.getElementById('previewWithFee');

        if (previewTotal) previewTotal.textContent = `Rs.${totalCost.toLocaleString('en', {minimumFractionDigits: 2})}`;
        if (previewEffective) previewEffective.textContent = `Rs.${effectivePerShare.toLocaleString('en', {minimumFractionDigits: 2})}`;
        if (previewWithFee) previewWithFee.textContent = `Rs.${totalWithFee.toLocaleString('en', {minimumFractionDigits: 2})}`;
    }

    if (qtyField) qtyField.addEventListener('input', updateCostPreview);
    if (priceField) priceField.addEventListener('input', updateCostPreview);
    if (feeField) feeField.addEventListener('input', updateCostPreview);

    // Initial calculation
    updateCostPreview();


    // ── Toggle Purchase Section for Watchlist ──────────────────────────
    const typeSelect = document.querySelector('[name="stock_type"]');
    const purchaseSection = document.getElementById('purchaseSection');

    function togglePurchaseSection() {
        if (!typeSelect || !purchaseSection) return;
        if (typeSelect.value === 'WATCHLIST') {
            purchaseSection.style.display = 'none';
        } else {
            purchaseSection.style.display = 'block';
        }
    }

    if (typeSelect) {
        typeSelect.addEventListener('change', togglePurchaseSection);
        togglePurchaseSection(); // Initial state
    }


    // ── Daily Price Form: Candle Validation ───────────────────────────
    const dailyPriceForm = document.getElementById('dailyPriceForm');
    if (dailyPriceForm) {
        dailyPriceForm.addEventListener('submit', function(e) {
            const open = parseFloat(document.querySelector('[name="open"]')?.value) || 0;
            const high = parseFloat(document.querySelector('[name="high"]')?.value) || 0;
            const low = parseFloat(document.querySelector('[name="low"]')?.value) || 0;
            const close = parseFloat(document.querySelector('[name="close"]')?.value) || 0;

            let errors = [];
            if (low > high) errors.push('Low cannot be greater than High');
            if (open > high) errors.push('Open cannot be greater than High');
            if (open < low) errors.push('Open cannot be less than Low');
            if (close > high) errors.push('Close cannot be greater than High');
            if (close < low) errors.push('Close cannot be less than Low');

            if (errors.length > 0) {
                e.preventDefault();
                alert('Validation Error:\n' + errors.join('\n'));
            }
        });
    }
});
