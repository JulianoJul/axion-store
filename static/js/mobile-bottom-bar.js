document.addEventListener('DOMContentLoaded', function() {
    const bottomBar = document.getElementById('mobileBottomBar');
    const profileOverlay = document.getElementById('mobileProfileOverlay');
    const searchOverlay = document.getElementById('mobileSearchOverlay');

    if (!bottomBar) return;

    let lastScroll = 0;
    let isScrolling;

    // Auto-hide en scroll
    window.addEventListener('scroll', function() {
        clearTimeout(isScrolling);

        const currentScroll = window.pageYOffset;

        if (currentScroll > lastScroll && currentScroll > 100) {
            bottomBar.classList.add('hidden');
        } else {
            bottomBar.classList.remove('hidden');
        }

        lastScroll = currentScroll;

        isScrolling = setTimeout(function() {
            bottomBar.classList.remove('hidden');
        }, 150);
    });

    // Botones de navegación
    document.querySelectorAll('.mobile-nav-btn').forEach(btn => {
        btn.addEventListener('click', function() {
            const action = this.dataset.action;

            if (action === 'profile') {
                if (profileOverlay) profileOverlay.style.display = 'flex';
            } else if (action === 'search') {
                if (searchOverlay) searchOverlay.style.display = 'flex';
                // Focus en el input de búsqueda
                setTimeout(() => {
                    const searchInput = document.getElementById('mobileSearchInput');
                    if (searchInput) searchInput.focus();
                }, 100);
            } else if (action === 'wishlist') {
                window.location.href = '/wishlist';
            } else if (action === 'home') {
                window.location.href = '/home';
            }
        });
    });

    // Cerrar overlays
    document.querySelectorAll('.close-overlay').forEach(btn => {
        btn.addEventListener('click', function() {
            if (profileOverlay) profileOverlay.style.display = 'none';
            if (searchOverlay) searchOverlay.style.display = 'none';
        });
    });

    // Cerrar al hacer clic fuera
    [profileOverlay, searchOverlay].forEach(overlay => {
        if (overlay) {
            overlay.addEventListener('click', function(e) {
                if (e.target === overlay) {
                    overlay.style.display = 'none';
                }
            });
        }
    });

    // ============================================================
    // BÚSQUEDA MÓVIL
    // ============================================================

    const mobileSearchInput = document.getElementById('mobileSearchInput');
    const mobileSearchSettingsBtn = document.getElementById('mobileSearchSettingsBtn');
    const mobileSearchFilters = document.getElementById('mobileSearchFilters');
    const applyFiltersMobile = document.getElementById('applyFiltersMobile');

    // Toggle filtros móviles
    if (mobileSearchSettingsBtn && mobileSearchFilters) {
        mobileSearchSettingsBtn.addEventListener('click', function() {
            if (mobileSearchFilters.style.display === 'none' || !mobileSearchFilters.style.display) {
                mobileSearchFilters.style.display = 'block';
            } else {
                mobileSearchFilters.style.display = 'none';
            }
        });
    }

    // Seleccionar categoría móvil
    document.querySelectorAll('.category-chip-mobile').forEach(chip => {
        chip.addEventListener('click', function(e) {
            e.preventDefault();
            document.querySelectorAll('.category-chip-mobile').forEach(c => c.classList.remove('active'));
            this.classList.add('active');
        });
    });

    // Aplicar búsqueda móvil
    if (applyFiltersMobile) {
        applyFiltersMobile.addEventListener('click', function() {
            const query = mobileSearchInput ? mobileSearchInput.value.trim() : '';
            const activeCategory = document.querySelector('.category-chip-mobile.active');
            const categoria = activeCategory ? activeCategory.dataset.cat : 'all';
            const sortInput = document.querySelector('input[name="sort_mobile"]:checked');
            const sort = sortInput ? sortInput.value : 'nombre';

            const params = new URLSearchParams();
            if (query) params.append('q', query);
            if (categoria && categoria !== 'all') params.append('categoria', categoria);
            if (sort && sort !== 'nombre') params.append('sort', sort);

            const searchUrl = '/search' + (params.toString() ? '?' + params.toString() : '');
            window.location.href = searchUrl;
        });
    }

    // Enter para buscar en móvil
    if (mobileSearchInput) {
        mobileSearchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                if (applyFiltersMobile) {
                    applyFiltersMobile.click();
                }
            }
        });
    }
});
