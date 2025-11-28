document.addEventListener('DOMContentLoaded', function() {
    const floatingCart = document.getElementById('floatingCart');
    if (!floatingCart) return;

    const cartBtn = floatingCart.querySelector('.floating-cart-btn');
    const cartPreview = floatingCart.querySelector('.floating-cart-preview');
    const cartCountEl = document.getElementById('floatingCartCount');

    // If we are inside the cart page, hide floating cart to avoid duplicate UI
    try {
        if (window.location && window.location.pathname && window.location.pathname.indexOf('/cart') !== -1) {
            floatingCart.style.display = 'none';
            // still return to avoid attaching events that are unnecessary
        }
    } catch (e) {}

    // Toggle preview
    cartBtn.addEventListener('click', function(e) {
        e.stopPropagation();
        const isVisible = cartPreview.style.display === 'block';
        cartPreview.style.display = isVisible ? 'none' : 'block';

        if (!isVisible) {
            loadCartPreview();
        }
    });

    // Cerrar al hacer clic fuera
    document.addEventListener('click', function(e) {
        if (!floatingCart.contains(e.target)) {
            cartPreview.style.display = 'none';
        }
    });

    // Cargar preview del carrito
    async function loadCartPreview() {
        try {
            const response = await fetch('/api/cart_preview');
            const data = await response.json();

            const itemsHTML = data.items.map(item => `
            <div class="cart-preview-item">
            <img src="${item.imagen}" alt="${item.nombre}">
            <div>
            <h6>${item.nombre}</h6>
            <p>${item.cantidad} x $${item.precio.toFixed(2)}</p>
            </div>
            </div>
            `).join('');

            document.getElementById('cartItems').innerHTML = itemsHTML || '<p class="text-muted">Carrito vacío</p>';

        } catch (error) {
            console.error('Error cargando carrito:', error);
        }
    }

    // Actualizar contador en tiempo real
    function updateCartCount(count) {
        cartCountEl.textContent = count;
        cartCountEl.style.display = count > 0 ? 'flex' : 'none';
    }

    // Escuchar eventos de agregar al carrito
    document.addEventListener('cart-updated', function(e) {
        if (e.detail && e.detail.cart_count !== undefined) {
            updateCartCount(e.detail.cart_count);
        }
    });

    // When navigating back/forward (bfcache), refresh cart counts to avoid stale UI
    window.addEventListener('pageshow', async function(e) {
        try {
            const resp = await fetch('/api/cart_preview', { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
            if (!resp.ok) return;
            const data = await resp.json();
            if (data && typeof data.total_items !== 'undefined') {
                // Broadcast the fresh count
                document.dispatchEvent(new CustomEvent('cart-updated', { detail: { cart_count: data.total_items } }));
            }
        } catch (err) {
            console.error('Error refreshing cart preview on pageshow', err);
        }
    });
});
