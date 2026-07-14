document.addEventListener('DOMContentLoaded', function() {
    const navLinks = document.querySelectorAll('.user-center-nav .nav-link');
    const contentPanels = document.querySelectorAll('.user-center-main .content-panel');

    function switchTab(targetId) {
        contentPanels.forEach(panel => {
            panel.classList.remove('active');
            if (panel.id === targetId) {
                panel.classList.add('active');
            }
        });

        navLinks.forEach(link => {
            link.classList.remove('active');
            if (link.dataset.target === targetId) {
                link.classList.add('active');
            }
        });
    }

    navLinks.forEach(link => {
        link.addEventListener('click', function(e) {
            e.preventDefault();
            const targetId = this.dataset.target;
            window.location.hash = targetId;
            switchTab(targetId);
        });
    });

    // Check for hash on page load
    const currentHash = window.location.hash.substring(1);
    if (currentHash) {
        switchTab(currentHash);
    } else {
        // Default to profile if no hash
        switchTab('profile');
    }
});

