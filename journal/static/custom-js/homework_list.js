// Модальное окно удаления домашнего задания.
// При открытии берём данные с нажатой кнопки и подставляем их в форму окна.
document.addEventListener('DOMContentLoaded', () => {
    const modal = document.getElementById('hwDeleteModal');
    if (!modal) return;

    const form = document.getElementById('hwDeleteForm');
    const name = document.getElementById('hwDeleteName');
    const group = document.getElementById('hwDeleteGroup');

    modal.addEventListener('show.bs.modal', (event) => {
        const button = event.relatedTarget; // кнопка-корзина, по которой кликнули
        form.action = button.dataset.url;
        name.textContent = `«${button.dataset.title}»`;
        group.textContent = button.dataset.group;
    });

    // Защита от двойного нажатия «Удалить»
    form.addEventListener('submit', () => {
        form.querySelector('[type="submit"]').disabled = true;
    });
});
