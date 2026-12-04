// Add recipe ingredient forms without submitting or reloading the page.
(function () {
    const rows = document.getElementById('ingredient-rows');
    const template = document.getElementById('ingredient-empty-form');
    const button = document.getElementById('add-ingredient-row');
    const status = document.getElementById('ingredient-row-status');
    if (!rows || !template || !button) return;
    const form = rows.closest('form');
    const total = form.querySelector('input[name$="-TOTAL_FORMS"]');
    if (!total) return;
    const prefix = total.name.slice(0, -'-TOTAL_FORMS'.length);
    const maximum = form.elements.namedItem(prefix + '-MAX_NUM_FORMS');
    function atLimit() {
        return maximum && maximum.value !== '' && Number(total.value) >= Number(maximum.value);
    }
    button.disabled = !!atLimit();
    button.addEventListener('click', function () {
        if (atLimit()) return;
        const index = Number(total.value);
        const holder = document.createElement('template');
        holder.innerHTML = template.innerHTML.replace(/__prefix__/g, String(index));
        const row = holder.content.querySelector('.ingredient-row');
        const select = row.querySelector('select[name$="-ingredient"]');
        // Copy current choices, including ingredients added through the modal.
        const choices = rows.querySelectorAll('select[name$="-ingredient"]');
        if (select) {
            const known = new Set(Array.from(select.options, option => option.value));
            choices.forEach(source => Array.from(source.options).forEach(option => {
                if (!known.has(option.value)) {
                    select.add(new Option(option.text, option.value));
                    known.add(option.value);
                }
            }));
            select.value = '';
        }
        rows.appendChild(holder.content);
        total.value = String(index + 1);
        button.disabled = !!atLimit();
        if (status) status.textContent = `Ingredient row ${index + 1} added.`;
        if (select) select.focus();
    });
})();
