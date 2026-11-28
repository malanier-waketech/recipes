
document.addEventListener("DOMContentLoaded", function () {

    const modal = document.getElementById("ingredientModal");
    const form = document.getElementById("newIngredientForm");
    const nameInput = document.getElementById("ingredientName");
    const errorBox = document.getElementById("ingredientError");

    if (!modal || !form) return;

    let activeDropdown = null;

    modal.addEventListener("show.bs.modal", function (event) {

        const button = event.relatedTarget;

        activeDropdown = document.getElementById(
            button.dataset.selectId
        );

        form.reset();
        errorBox.textContent = "";
    });

    modal.addEventListener("shown.bs.modal", function () {
        nameInput.focus();
    });

    form.addEventListener("submit", async function (event) {

        event.preventDefault();

        errorBox.textContent = "";

        const submitButton = modal.querySelector(
            'button[type="submit"]'
        );

        submitButton.disabled = true;

        try {

            const response = await fetch(form.action, {
                method: "POST",
                body: new FormData(form),
                credentials: "same-origin"
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error || "Unable to add ingredient."
                );
            }

            // Update every ingredient dropdown.
            const dropdowns = document.querySelectorAll(
                'select[name$="-ingredient"]'
            );

            dropdowns.forEach(function (dropdown) {

                const exists = Array.from(dropdown.options).some(
                    option => option.value === String(data.id)
                );

                if (!exists) {
                    dropdown.add(
                        new Option(data.name, data.id)
                    );
                }

            });

            // Select the ingredient in the active row.
            if (activeDropdown) {
                activeDropdown.value = String(data.id);

                activeDropdown.dispatchEvent(
                    new Event("change", { bubbles: true })
                );
            }

            bootstrap.Modal.getOrCreateInstance(modal).hide();

            form.reset();

        } catch (error) {

            errorBox.textContent = error.message;

        } finally {

            submitButton.disabled = false;

        }

    });

});
