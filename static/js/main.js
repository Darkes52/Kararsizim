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

// Voting: one tap sends the vote and fills the result bars without a reload.
(function () {
  const form = document.getElementById("vote-form");
  if (!form) return;

  const buttons = form.querySelectorAll(".choice");
  const status = form.querySelector(".vote-status");
  const setDisabled = (value) => buttons.forEach((button) => { button.disabled = value; });
  const cookie = (name) =>
    document.cookie.split("; ").find((part) => part.startsWith(`${name}=`))?.split("=")[1] ?? "";

  function showResults(data) {
    data.options.forEach((option) => {
      const button = form.querySelector(`.choice[value="${option.id}"]`);
      if (!button) return;
      const chosen = option.id === data.selected;
      button.classList.toggle("selected", chosen);
      button.querySelector(".mine").hidden = !chosen;
      button.querySelector(".bar").style.width = `${option.percent}%`;
      button.querySelector(".result").textContent = `%${option.percent} · ${option.votes} oy`;
    });
    document.querySelector("[data-total]").textContent = `${data.total} oy`;
    document.querySelector("[data-vote-hint]")?.remove();
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const chosen = event.submitter;
    if (!chosen) return;
    const body = new FormData(form);
    body.set("option", chosen.value);
    setDisabled(true);
    status.textContent = "";
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "X-CSRFToken": cookie("csrftoken"), Accept: "application/json" },
        body,
      });
      const data = await response.json();
      status.textContent = data.message;
      if (data.options) showResults(data);
      else if (response.status !== 403) setDisabled(false);
    } catch {
      status.textContent = "Oy gönderilemedi. Sayfayı yenileyip tekrar dene.";
      setDisabled(false);
    }
  });
})();

// Toasts fade away on their own; errors stay a little longer.
document.querySelectorAll(".toast").forEach((toast) => {
  setTimeout(() => {
    toast.classList.add("leaving");
    setTimeout(() => toast.remove(), 400);
  }, toast.classList.contains("error") ? 7000 : 4000);
});
