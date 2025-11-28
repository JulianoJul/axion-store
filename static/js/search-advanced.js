/**
 * search-advanced.js
 * Búsqueda avanzada con dropdown, filtros y tecla ESC
 */

document.addEventListener('DOMContentLoaded', function() {
    const searchInput = document.getElementById('searchInput');
    const searchDropdown = document.getElementById('searchDropdown');
    const searchOverlay = document.getElementById('searchOverlay');
    const searchSettingsBtn = document.getElementById('searchSettingsBtn');
    const searchFilters = document.getElementById('searchFilters');
    const catPrev = document.getElementById('catPrev');
    const catNext = document.getElementById('catNext');
    const categoriesTrack = document.querySelector('.categories-track');
    const applyFiltersBtn = document.getElementById('applyFilters');

    if (!searchInput || !searchDropdown) return;

    /**
     * Abrir dropdown de búsqueda
     */
    function openSearchDropdown() {
        if (searchDropdown) searchDropdown.style.display = 'block';
        if (searchOverlay) searchOverlay.style.display = 'block';
    }

    /**
     * Cerrar dropdown de búsqueda
     */
    function closeSearchDropdown() {
        if (searchDropdown) searchDropdown.style.display = 'none';
        if (searchOverlay) searchOverlay.style.display = 'none';
        if (searchFilters) searchFilters.style.display = 'none';
    }

    // Abrir al hacer focus en el input
    searchInput.addEventListener('focus', openSearchDropdown);

    // Abrir al hacer clic en el botón de settings
    if (searchSettingsBtn) {
        searchSettingsBtn.addEventListener('click', function(e) {
            e.stopPropagation();
            openSearchDropdown();
            // Toggle filtros
            if (searchFilters) {
                searchFilters.style.display = searchFilters.style.display === 'none' ? 'block' : 'none';
            }
        });
    }

    // Cerrar al hacer clic en overlay
    if (searchOverlay) {
        searchOverlay.addEventListener('click', closeSearchDropdown);
    }

    // Cerrar con tecla ESC
    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            closeSearchDropdown();
            searchInput.blur();
        }
    });

    // Scroll de categorías
    if (catPrev && categoriesTrack) {
        catPrev.addEventListener('click', function() {
            categoriesTrack.scrollBy({ left: -200, behavior: 'smooth' });
        });
    }

    if (catNext && categoriesTrack) {
        catNext.addEventListener('click', function() {
            categoriesTrack.scrollBy({ left: 200, behavior: 'smooth' });
        });
    }

    // Seleccionar categoría
    document.querySelectorAll('.category-chip').forEach(chip => {
        chip.addEventListener('click', function(e) {
            e.preventDefault();
            document.querySelectorAll('.category-chip').forEach(c => c.classList.remove('active'));
            this.classList.add('active');
        });
    });

    // Aplicar filtros
    if (applyFiltersBtn) {
        applyFiltersBtn.addEventListener('click', function() {
            const query = searchInput.value.trim();
            // Require at least 2 characters
            if (query && query.length < 2) {
                // show inline helper
                let helper = document.getElementById('search-helper-msg');
                if (!helper) {
                    helper = document.createElement('div');
                    helper.id = 'search-helper-msg';
                    helper.style.color = '#d9534f';
                    helper.style.marginTop = '6px';
                    helper.style.fontSize = '0.9rem';
                    searchDropdown.insertBefore(helper, searchFilters);
                }
                helper.textContent = 'Ingrese al menos 2 letras para buscar.';
                return;
            }
            const activeCategory = document.querySelector('.category-chip.active');
            const categoria = activeCategory ? activeCategory.dataset.cat : 'all';
            const sortInput = document.querySelector('input[name="sort"]:checked');
            const sort = sortInput ? sortInput.value : 'nombre';

            const params = new URLSearchParams();
            if (query) params.append('q', query);
            if (categoria && categoria !== 'all') params.append('categoria', categoria);
            params.append('sort', sort);

            window.location.href = `/search?${params.toString()}`;
        });
    }

    // Enter para buscar
    searchInput.addEventListener('keypress', function(e) {
        if (e.key === 'Enter') {
            e.preventDefault();
            const query = this.value.trim();
            if (query.length < 2) {
                // brief visual cue
                if (searchDropdown) {
                    let helper = document.getElementById('search-helper-msg');
                    if (!helper) {
                        helper = document.createElement('div');
                        helper.id = 'search-helper-msg';
                        helper.style.color = '#d9534f';
                        helper.style.marginTop = '6px';
                        helper.style.fontSize = '0.9rem';
                        searchDropdown.insertBefore(helper, searchFilters);
                    }
                    helper.textContent = 'Ingrese al menos 2 letras para buscar.';
                }
                return;
            }

            if (applyFiltersBtn) {
                applyFiltersBtn.click();
            } else {
                if (query) {
                    window.location.href = `/search?q=${encodeURIComponent(query)}`;
                }
            }
        }
    });

    // Mobile search input (simple behaviour)
    const mobileSearchInput = document.getElementById('mobileSearchInput');
    if (mobileSearchInput) {
        mobileSearchInput.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                e.preventDefault();
                const q = this.value.trim();
                if (q.length < 2) {
                    // show small alert
                    alert('Ingrese al menos 2 letras para buscar.');
                    return;
                }
                window.location.href = `/search?q=${encodeURIComponent(q)}`;
            }
        });
    }
});
