document.addEventListener('DOMContentLoaded', function() {
    // Agregar al carrito desde home
    document.querySelectorAll('.btn-add-cart').forEach(btn => {
        btn.addEventListener('click', async function() {
            // Prevent duplicate submissions if already sending
            if (this.dataset.sending === '1') return;
            this.dataset.sending = '1';

            const productId = this.dataset.productId;
            const originalContent = this.innerHTML;

            try {
                this.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Agregando...';
                this.disabled = true;

                const response = await fetch(`/add_to_cart/${productId}`, {
                    headers: { 'X-Requested-With': 'XMLHttpRequest' }
                });

                const data = await response.json();

                if (data.status === 'ok') {
                    this.innerHTML = '<i class="fas fa-check"></i> ¡Agregado!';
                    this.classList.add('btn-success');

                    // Emitir evento global para actualizar contadores (floating cart, navbar, etc.)
                    document.dispatchEvent(new CustomEvent('cart-updated', {
                        detail: { cart_count: data.cart_count }
                    }));

                    setTimeout(() => {
                        this.innerHTML = originalContent;
                        this.classList.remove('btn-success');
                        this.disabled = false;
                    }, 2000);
                } else {
                    throw new Error(data.message || 'Error');
                }

            } catch (error) {
                this.innerHTML = '<i class="fas fa-times"></i> Error';
                this.classList.add('btn-danger');

                setTimeout(() => {
                    this.innerHTML = originalContent;
                    this.classList.remove('btn-danger');
                    this.disabled = false;
                }, 2000);
            } finally {
                // always clear sending flag
                delete this.dataset.sending;
            }
        });
    });
});
