const checklist = document.querySelector('#ingredient-checklist');
if (checklist) {
    const items = [...checklist.querySelectorAll('input[type="checkbox"]')];
    const progress = document.querySelector('#ingredient-progress');
    const status = document.querySelector('#ingredient-status');
    const update = () => {
        const count = items.filter(item => item.checked).length;
        progress.max = items.length || 1;
        progress.value = count;
        status.textContent = `${count} of ${items.length} ingredients ready`;
    };
    checklist.addEventListener('change', update);
    document.querySelector('#reset-ingredients').addEventListener('click', () => {
        items.forEach(item => item.checked = false);
        update();
    });
    update();
}
document.querySelectorAll('[data-recipe-image]').forEach(img => {
    const fallback = () => { img.hidden = true; };
    img.addEventListener('error', fallback);
    if (img.complete && !img.naturalWidth) fallback();
});
