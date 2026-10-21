document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.toast').forEach((toast, i) => {
        // slide in (small stagger if there are several)
        setTimeout(() => toast.classList.add('show'), 100 + i * 150);

        // slide out after 3 seconds, then remove from the DOM
        setTimeout(() => {
            toast.classList.remove('show');
            toast.addEventListener('transitionend', () => toast.remove(), { once: true });
        }, 3100 + i * 150);
    });
});