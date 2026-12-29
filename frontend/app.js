const form = document.querySelector("#task-form");
const list = document.querySelector("#task-list");
const message = document.querySelector("#message");
const idInput = document.querySelector("#task-id");
const titleInput = document.querySelector("#title");
const descriptionInput = document.querySelector("#description");
const statusInput = document.querySelector("#status");
const submitButton = document.querySelector("#submit-button");
const cancelButton = document.querySelector("#cancel-button");

const statusLabels = {
  pending: "Pendiente",
  in_progress: "En progreso",
  completed: "Completada",
};

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options.headers,
    },
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(result.error || "No fue posible completar la operación.");
  }
  return response.status === 204 ? null : response.json();
}

function showMessage(text, isError = false) {
  message.textContent = text;
  message.classList.toggle("error", isError);
}

function resetForm() {
  form.reset();
  idInput.value = "";
  submitButton.textContent = "Crear tarea";
  cancelButton.hidden = true;
}

function taskElement(task) {
  const item = document.createElement("li");
  item.className = "task-card";

  const content = document.createElement("div");
  content.className = "task-content";
  const title = document.createElement("h3");
  title.textContent = task.title;
  const description = document.createElement("p");
  description.textContent = task.description || "Sin descripción";
  const status = document.createElement("span");
  status.className = `status status-${task.status}`;
  status.textContent = statusLabels[task.status] || task.status;
  content.append(title, description, status);

  const actions = document.createElement("div");
  actions.className = "task-actions";
  const edit = document.createElement("button");
  edit.className = "secondary";
  edit.type = "button";
  edit.textContent = "Editar";
  edit.addEventListener("click", () => {
    idInput.value = task.id;
    titleInput.value = task.title;
    descriptionInput.value = task.description;
    statusInput.value = task.status;
    submitButton.textContent = "Guardar cambios";
    cancelButton.hidden = false;
    titleInput.focus();
  });

  const remove = document.createElement("button");
  remove.className = "danger";
  remove.type = "button";
  remove.textContent = "Eliminar";
  remove.addEventListener("click", async () => {
    if (!window.confirm(`¿Eliminar "${task.title}"?`)) return;
    try {
      await api(`/api/tasks/${task.id}`, { method: "DELETE" });
      await loadTasks();
      showMessage("Tarea eliminada.");
    } catch (error) {
      showMessage(error.message, true);
    }
  });
  actions.append(edit, remove);
  item.append(content, actions);
  return item;
}

async function loadTasks() {
  try {
    const tasks = await api("/api/tasks");
    list.replaceChildren(...tasks.map(taskElement));
    document.querySelector("#empty-state").hidden = tasks.length > 0;
  } catch (error) {
    showMessage(error.message, true);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const task = {
    title: titleInput.value,
    description: descriptionInput.value,
    status: statusInput.value,
  };
  const id = idInput.value;
  try {
    await api(id ? `/api/tasks/${id}` : "/api/tasks", {
      method: id ? "PUT" : "POST",
      body: JSON.stringify(task),
    });
    resetForm();
    await loadTasks();
    showMessage(id ? "Tarea actualizada." : "Tarea creada.");
  } catch (error) {
    showMessage(error.message, true);
  }
});

cancelButton.addEventListener("click", resetForm);
document.querySelector("#refresh-button").addEventListener("click", loadTasks);
loadTasks();
