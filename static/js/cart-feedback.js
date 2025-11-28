/**
 * cart-feedback.js
 * Maneja animaciones de feedback inline para acciones de carrito
 * Muestra check ✓ verde cuando se agrega exitosamente
 * Muestra X roja cuando falla
 */

document.addEventListener('DOMContentLoaded', function() {
    // Interceptar clicks en botones 'add-to-cart'
    document.querySelectorAll('.add-to-cart-btn').forEach(btn => {
        btn.addEventListener('click', function(e) {
            e.preventDefault();
            const href = btn.getAttribute('href');
            const img = btn.dataset.image || null;
            const productId = btn.dataset.productId || null;

            if (!href) return;

            // Guardar contenido original del botón
            const originalContent = btn.innerHTML;
            const originalClasses = btn.className;

            // Mostrar loading
            btn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Agregando...';
            btn.disabled = true;

            // Realizar petición AJAX
            fetch(href, {
                method: 'GET',
                credentials: 'same-origin',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
            .then(resp => {
                if (!resp.ok) throw new Error('Error en la respuesta');
                return resp.json();
            })
            .then(json => {
                if (json.status === 'ok' || json.status === 'success') {
                    // ✅ ÉXITO - Mostrar check verde
                    showSuccessFeedback(btn, originalContent, originalClasses, productId, json.cart_count);
                } else {
                    // ❌ ERROR - Mostrar X roja
                    showErrorFeedback(btn, originalContent, originalClasses, json.message || 'Error al agregar');
                }
            })
            .catch(err => {
                console.error('Error:', err);
                // ❌ ERROR DE RED
                showErrorFeedback(btn, originalContent, originalClasses, 'Error de conexión');
            });
        });
    });

    /**
     * Muestra feedback de éxito con check verde
     */
    function showSuccessFeedback(btn, originalContent, originalClasses, productId, cartCount) {
        // Fade out al contenido actual
        btn.style.transition = 'opacity 0.3s ease';
        btn.style.opacity = '0';

        setTimeout(() => {
            // Mostrar check verde
            btn.className = 'btn btn-success';
            btn.innerHTML = '<i class="fas fa-check"></i> ¡Agregado!';
            btn.style.opacity = '1';

            // Actualizar contador del carrito si existe
            if (cartCount !== undefined) {
                updateCartCount(cartCount);
            }

            // Actualizar stock en la UI si existe
            if (productId) {
                updateStockDisplay(productId);
            }

            // Después de 2 segundos, fade out del check
            setTimeout(() => {
                btn.style.opacity = '0';

                setTimeout(() => {
                    // Restaurar contenido original
                    btn.className = originalClasses;
                    btn.innerHTML = originalContent;
                    btn.disabled = false;
                    btn.style.opacity = '1';
                }, 300);
            }, 2000);
        }, 300);
    }

    /**
     * Muestra feedback de error con X roja
     */
    function showErrorFeedback(btn, originalContent, originalClasses, message) {
        // Fade out
        btn.style.transition = 'opacity 0.3s ease';
        btn.style.opacity = '0';

        setTimeout(() => {
            // Mostrar X roja
            btn.className = 'btn btn-danger';
            btn.innerHTML = '<i class="fas fa-times"></i> Error';
            btn.style.opacity = '1';

            // Mostrar mensaje de error
            if (message) {
                showErrorToast(message);
            }

            // Después de 2 segundos, restaurar
            setTimeout(() => {
                btn.style.opacity = '0';

                setTimeout(() => {
                    btn.className = originalClasses;
                    btn.innerHTML = originalContent;
                    btn.disabled = false;
                    btn.style.opacity = '1';
                }, 300);
            }, 2000);
        }, 300);
    }

    /**
     * Actualiza el contador del carrito en el navbar
     */
    function updateCartCount(count) {
        const cartCountDesktop = document.getElementById('cart-count');
        const cartCountMobile = document.getElementById('cart-count-mobile');

        if (cartCountDesktop) {
            cartCountDesktop.textContent = count;
            cartCountDesktop.style.display = count > 0 ? '' : 'none';
        }

        if (cartCountMobile) {
            cartCountMobile.textContent = count;
            cartCountMobile.style.display = count > 0 ? '' : 'none';
        }
        // Also update floating cart badge if present
        const floatingCount = document.getElementById('floatingCartCount');
        if (floatingCount) {
            floatingCount.textContent = count;
            floatingCount.style.display = count > 0 ? 'flex' : 'none';
        }

        // Broadcast to other listeners
        broadcastCartUpdate(count);
    }

    // Dispatch global event so other components update (floating cart, base listeners)
    function broadcastCartUpdate(count) {
        try {
            document.dispatchEvent(new CustomEvent('cart-updated', { detail: { cart_count: count } }));
        } catch (e) {
            // ignore
        }
    }

    /**
     * Actualiza la visualización del stock
     */
    function updateStockDisplay(productId) {
        const stockElements = document.querySelectorAll(`[data-stock-product-id="${productId}"]`);

        stockElements.forEach(el => {
            const countEl = el.querySelector('.stock-count');
            if (!countEl) return;

            let currentStock = parseInt(countEl.textContent) || 0;
            if (currentStock > 0) {
                currentStock--;
                countEl.textContent = currentStock;

                // Actualizar clases según el stock restante
                const parent = countEl.parentElement;
                parent.classList.remove('text-success', 'text-warning', 'text-danger');

                if (currentStock <= 0) {
                    // Reemplazar con badge de agotado
                    el.innerHTML = '<span class="badge bg-danger">AGOTADO</span>';
                } else if (currentStock <= 5) {
                    parent.classList.add('text-danger');
                    parent.innerHTML = `¡Solo quedan <span class="stock-count">${currentStock}</span>!`;
                } else if (currentStock <= 10) {
                    parent.classList.add('text-warning');
                } else {
                    parent.classList.add('text-success');
                }
            }

            // Deshabilitar botón si no hay stock
            if (currentStock <= 0) {
                const addBtn = document.querySelector(`.add-to-cart-btn[data-product-id="${productId}"]`);
                if (addBtn) {
                    addBtn.classList.remove('btn-primary-custom');
                    addBtn.classList.add('btn-secondary');
                    addBtn.setAttribute('disabled', 'disabled');
                    addBtn.innerHTML = '<i class="fas fa-ban"></i> No Disponible';
                }
            }
        });
    }

    /**
     * Muestra un toast de error pequeño
     */
    function showErrorToast(message) {
        const toast = document.createElement('div');
        toast.className = 'error-toast';
        toast.innerHTML = `
        <i class="fas fa-exclamation-circle"></i>
        <span>${escapeHtml(message)}</span>
        `;

        // Añadir estilos inline
        Object.assign(toast.style, {
            position: 'fixed',
            bottom: '80px',
            right: '20px',
            background: '#dc3545',
            color: '#fff',
            padding: '0.75rem 1rem',
            borderRadius: '8px',
            boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
                      zIndex: '10000',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '0.5rem',
                      animation: 'slideInUp 0.3s ease',
                      maxWidth: '300px'
        });

        document.body.appendChild(toast);

        // Auto-remover después de 3 segundos
        setTimeout(() => {
            toast.style.animation = 'fadeOut 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }, 3000);
    }

    /**
     * Escapa HTML para prevenir XSS
     */
    function escapeHtml(unsafe) {
        return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
    }
});

// Añadir estilos para animaciones
const style = document.createElement('style');
style.textContent = `
@keyframes slideInUp {
    from {
        transform: translateY(20px);
        opacity: 0;
    }
    to {
        transform: translateY(0);
        opacity: 1;
    }
}

@keyframes fadeOut {
    from {
        opacity: 1;
    }
    to {
        opacity: 0;
    }
}

.error-toast {
    font-size: 0.9rem;
    font-weight: 500;
}

.error-toast i {
    font-size: 1.1rem;
}
`;
document.head.appendChild(style);
