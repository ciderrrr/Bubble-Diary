"use strict";

const hexColor = /^#[0-9a-f]{6}$/i;

document.querySelectorAll("[data-color-field]").forEach((field) => {
  const text = field.querySelector("[data-color-text]");
  const picker = field.querySelector("[data-color-picker]");
  const sliders = Array.from(field.querySelectorAll("[data-color-channel]"));
  const swatches = field.closest("form").querySelectorAll("[data-swatch]");

  function updateColor() {
    const color = hexColor.test(text.value) ? text.value.toUpperCase() : null;
    swatches.forEach((swatch) => {
      swatch.setAttribute("aria-pressed", String(swatch.dataset.swatch.toUpperCase() === color));
    });
    if (!color) return;
    picker.value = color;
    sliders.forEach((slider, index) => {
      slider.value = parseInt(color.slice(1 + index * 2, 3 + index * 2), 16);
    });
  }

  function setColor(color) {
    if (text.value === color) return;
    text.value = color;
    text.dispatchEvent(new Event("input", { bubbles: true }));
  }

  text.addEventListener("input", updateColor);
  picker.addEventListener("input", () => setColor(picker.value.toUpperCase()));
  picker.addEventListener("change", () => setColor(picker.value.toUpperCase()));
  swatches.forEach((swatch) => {
    swatch.addEventListener("click", () => setColor(swatch.dataset.swatch));
  });
  sliders.forEach((slider) => {
    slider.addEventListener("input", () => {
      const channels = sliders.map((channel) => Number(channel.value).toString(16).padStart(2, "0"));
      setColor("#" + channels.join("").toUpperCase());
    });
  });
  updateColor();
});

const fieldErrors = new WeakMap();
let errorCount = 0;

function fieldMessage(field) {
  if (field.name === "confirmation" && field.form.hasAttribute("data-live-validation")
      && field.value && field.value !== field.form.elements.password.value) {
    return "The passwords do not match.";
  }
  const state = field.validity;
  if (state.valid) return "";
  if (state.valueMissing && field.type === "checkbox") return "Select this checkbox to continue.";
  if (state.valueMissing && field.tagName === "SELECT") return "Choose an option.";
  if (state.valueMissing) return "Please fill out this field.";
  if (state.typeMismatch && field.type === "email") return "Enter a valid email address.";
  if (state.tooShort) return "Enter at least " + field.minLength + " characters.";
  if (state.tooLong) return "Enter no more than " + field.maxLength + " characters.";
  if (state.patternMismatch && field.dataset.patternMessage) return field.dataset.patternMessage;
  return "Enter a valid value for this field.";
}

function clearFieldError(field) {
  const error = fieldErrors.get(field);
  if (!error) return;
  error.message.remove();
  field.removeAttribute("aria-invalid");
  if (error.description) {
    field.setAttribute("aria-describedby", error.description);
  } else {
    field.removeAttribute("aria-describedby");
  }
  fieldErrors.delete(field);
}

function showFieldError(field, text) {
  const existing = fieldErrors.get(field);
  if (existing) {
    if (existing.message.textContent !== text) existing.message.textContent = text;
    return;
  }
  const message = document.createElement("span");
  message.id = "field-error-" + ++errorCount;
  message.className = "field-error";
  message.setAttribute("role", "alert");
  message.textContent = text;
  const label = field.closest("label");
  if (label && field.type !== "checkbox") {
    label.append(message);
  } else {
    (label || field).after(message);
  }

  const description = field.getAttribute("aria-describedby");
  field.setAttribute("aria-invalid", "true");
  field.setAttribute("aria-describedby", description ? description + " " + message.id : message.id);
  fieldErrors.set(field, { message, description });
}

function validateField(field) {
  const message = fieldMessage(field);
  if (message) {
    showFieldError(field, message);
  } else {
    clearFieldError(field);
  }
  return !message;
}

function updateFieldFeedback(event) {
  const field = event.target;
  if (event.isComposing) return;
  if (!field.willValidate || !field.form?.hasAttribute("data-live-validation")) {
    clearFieldError(field);
    return;
  }
  validateField(field);
  if (field.name === "password" && field.form.elements.confirmation.value) {
    validateField(field.form.elements.confirmation);
  }
}

document.addEventListener("input", updateFieldFeedback);
document.addEventListener("change", updateFieldFeedback);
document.addEventListener("compositionend", updateFieldFeedback);

const confirmation = document.getElementById("delete-confirmation");
const confirmationTitle = document.getElementById("delete-confirmation-title");
const confirmationMessage = document.getElementById("delete-confirmation-message");
const confirmationAction = document.getElementById("delete-confirmation-action");
const confirmedForms = new WeakSet();
let pendingDelete = null;

document.addEventListener("submit", (event) => {
  const form = event.target;
  const confirmed = confirmedForms.delete(form);
  let firstInvalid = null;
  for (const field of form.elements) {
    if (!field.willValidate) continue;
    if (!validateField(field)) firstInvalid ??= field;
  }
  if (firstInvalid) {
    event.preventDefault();
    const details = firstInvalid.closest("details");
    if (details) details.open = true;
    firstInvalid.focus();
    return;
  }
  if (form.dataset.confirm && !confirmed) {
    event.preventDefault();
    pendingDelete = { form, submitter: event.submitter };
    confirmationTitle.textContent = form.dataset.confirmTitle || "Confirm deletion";
    confirmationMessage.textContent = form.dataset.confirm;
    confirmationAction.textContent = form.dataset.confirmLabel || "Delete";
    confirmation.returnValue = "cancel";
    confirmation.showModal();
    return;
  }
  if (form.hasAttribute("data-submit-once") && event.submitter) {
    event.submitter.disabled = true;
  }
});

confirmation.addEventListener("close", () => {
  const request = pendingDelete;
  pendingDelete = null;
  if (request && confirmation.returnValue === "delete") {
    confirmedForms.add(request.form);
    request.form.requestSubmit(request.submitter ?? undefined);
  }
});

window.addEventListener("pageshow", () => {
  document.querySelectorAll("[data-submit-once] button[type='submit']").forEach((button) => {
    button.disabled = false;
  });
});

const dateFormatter = new Intl.DateTimeFormat("en-US", { dateStyle: "medium" });
const dateTimeFormatter = new Intl.DateTimeFormat("en-US", { dateStyle: "medium", timeStyle: "short" });
document.querySelectorAll("[data-local-date], [data-local-datetime]").forEach((time) => {
  const date = new Date(time.dateTime);
  const formatter = time.hasAttribute("data-local-datetime") ? dateTimeFormatter : dateFormatter;
  if (!Number.isNaN(date.valueOf())) time.textContent = formatter.format(date);
});

document.querySelectorAll("[data-report-filter]").forEach((form) => {
  const period = form.elements.period;
  const labels = form.querySelectorAll("[data-report-anchor], [data-report-custom]");
  function updateDates() {
    const custom = period.value === "custom";
    labels.forEach((label) => {
      const input = label.querySelector("input");
      label.hidden = label.hasAttribute("data-report-custom") !== custom;
      input.disabled = label.hidden;
      input.required = !label.hidden;
    });
  }
  period.addEventListener("change", updateDates);
  updateDates();
});
