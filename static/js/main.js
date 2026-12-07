// Poll creation form: add and remove option inputs, show character counts.
(function () {
  const list = document.getElementById("option-list");
  if (!list) return;

  const addButton = document.getElementById("add-option");
  const min = Number(list.dataset.min);
  const max = Number(list.dataset.max);
  const rows = () => list.querySelectorAll(".option-row");

  function refresh() {
    const all = rows();
    all.forEach((row, index) => {
      const input = row.querySelector("input");
      input.placeholder = `Seçenek ${index + 1}`;
      input.setAttribute("aria-label", `Seçenek ${index + 1}`);
      row.querySelector(".remove-option").hidden = all.length <= min;
    });
    addButton.hidden = all.length >= max;
  }

  addButton.addEventListener("click", () => {
    if (rows().length >= max) return;
    const row = rows()[0].cloneNode(true);
    row.querySelector("input").value = "";
    addButton.before(row);
    refresh();
    row.querySelector("input").focus();
  });

  list.addEventListener("click", (event) => {
    const button = event.target.closest(".remove-option");
    if (!button || rows().length <= min) return;
    button.closest(".option-row").remove();
    refresh();
  });

  document.querySelectorAll("[data-counter]").forEach((counter) => {
    const input = document.getElementById(counter.dataset.counter);
    if (!input || input.maxLength < 0) return;
    const update = () => { counter.textContent = `${input.value.length} / ${input.maxLength}`; };
    input.addEventListener("input", update);
    update();
  });

  refresh();
})();
