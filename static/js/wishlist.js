/**
 * wishlist.js - VERSIÓN UNIFICADA
 * Maneja agregar/quitar de wishlist con feedback visual
 */

document.addEventListener('DOMContentLoaded', function() {
  // Configuración
  const SHOW_TOAST = true;

  /**
   * Actualiza todos los contadores de wishlist en la página
   */
  function updateWishlistCount(count) {
    const selectors = [
      '#wishlist-count',
      '#sidebar-wishlist-count',
      '.wishlist-badge',
      '.mobile-badge'
    ];

    selectors.forEach(selector => {
      document.querySelectorAll(selector).forEach(el => {
        el.textContent = count;
        el.style.display = count > 0 ? '' : 'none';
      });
    });
  }

  /**
   * Envía acción al servidor
   */
  async function sendWishlistAction(productId, isCurrentlyIn) {
    const url = isCurrentlyIn
    ? `/remove_from_wishlist/${productId}`
    : `/add_to_wishlist/${productId}`;

    const response = await fetch(url, {
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
      credentials: 'same-origin'
    });

    if (!response.ok) {
      throw new Error('Network error: ' + response.status);
    }

    return response.json();
  }

  /**
   * Actualiza el estado visual del botón
   */
  function setButtonState(btn, inWishlist, newCount) {
    btn.dataset.inWishlist = inWishlist ? '1' : '0';
    btn.classList.toggle('in-wishlist', inWishlist);

    const icon = btn.querySelector('i');
    if (icon) {
      icon.className = inWishlist ? 'fas fa-heart' : 'far fa-heart';
    }

    if (typeof newCount !== 'undefined') {
      updateWishlistCount(newCount);
    }
  }

  /**
   * Animación de pulso en el botón
   */
  function pulseButton(btn) {
    if (!btn) return;
    btn.classList.add('pulse');
    setTimeout(() => btn.classList.remove('pulse'), 700);
  }

  /**
   * Muestra toast de feedback
   */
  function showToast(message, type) {
    if (!SHOW_TOAST) return;

    // Remover toasts anteriores
    document.querySelectorAll('.wishlist-toast').forEach(t => t.remove());

    const toast = document.createElement('div');
    toast.className = `wishlist-toast wishlist-toast-${type}`;

    const icons = {
      success: 'fa-heart',
      error: 'fa-exclamation-circle',
      info: 'fa-info-circle'
    };

    const colors = {
      success: '#28a745',
      error: '#dc3545',
      info: '#17a2b8'
    };

    toast.innerHTML = `
    <i class="fas ${icons[type] || icons.info}"></i>
    <span>${message}</span>
    `;

    Object.assign(toast.style, {
      position: 'fixed',
      bottom: '100px',
      right: '20px',
      background: colors[type] || colors.info,
      color: '#fff',
      padding: '0.75rem 1.25rem',
      borderRadius: '8px',
      boxShadow: '0 4px 12px rgba(0,0,0,0.2)',
                  zIndex: '10000',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '0.5rem',
                  animation: 'slideInUp 0.3s ease',
                  fontSize: '0.9rem',
                  fontWeight: '500'
    });

    document.body.appendChild(toast);

    // Auto-remover (3s)
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(100%)';
      toast.style.transition = 'all 0.3s ease';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  }

  /**
   * Event listener para botones de wishlist
   */
  document.body.addEventListener('click', async function(e) {
    const btn = e.target.closest('.btn-wishlist');
    if (!btn) return;

    e.preventDefault();
    e.stopPropagation();

    const productId = btn.dataset.productId;
    const isCurrentlyIn = btn.dataset.inWishlist === '1';

    // Animación inmediata
    pulseButton(btn);

    try {
      const json = await sendWishlistAction(productId, isCurrentlyIn);

      // Actualizar estado
      setButtonState(btn, !isCurrentlyIn, json.wishlist_count);

      // Mostrar feedback
      showToast(
        isCurrentlyIn ? 'Quitado de favoritos' : 'Agregado a favoritos',
        isCurrentlyIn ? 'info' : 'success'
      );

    } catch (err) {
      console.error('Wishlist action failed:', err);
      showToast('Error al actualizar favoritos', 'error');
    }
  });
});

// Estilos para animaciones
const wishlistStyles = document.createElement('style');
wishlistStyles.textContent = `
.btn-wishlist.pulse {
  animation: wishlist-pulse 0.65s ease;
}

@keyframes wishlist-pulse {
  0% { transform: scale(1); }
  30% { transform: scale(1.25); }
  60% { transform: scale(0.95); }
  100% { transform: scale(1); }
}

@keyframes slideInUp {
  from {
    opacity: 0;
    transform: translateY(20px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.wishlist-toast {
  transition: all 0.3s ease;
}
`;
document.head.appendChild(wishlistStyles);
