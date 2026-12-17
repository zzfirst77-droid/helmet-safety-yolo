"use strict";

// 图片选择预览、拖放交互和提交状态提示。
document.addEventListener("DOMContentLoaded", () => {
  const input = document.getElementById("id_image");
  const dropZone = document.getElementById("drop-zone");
  const preview = document.getElementById("image-preview");
  const previewWrap = document.getElementById("preview-wrap");
  const title = document.getElementById("file-title");
  const hint = document.getElementById("file-hint");
  const form = document.getElementById("upload-form");
  const submit = document.getElementById("submit-button");

  function showFile(file) {
    if (!file) return;
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    if (!allowed.includes(file.type)) {
      hint.textContent = "文件格式不支持，请选择 JPG、PNG 或 WebP 图片。";
      hint.classList.add("form-error");
      input.value = "";
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      hint.textContent = "图片超过 10 MB，请选择较小的图片。";
      hint.classList.add("form-error");
      input.value = "";
      return;
    }
    hint.classList.remove("form-error");
    title.textContent = file.name;
    hint.textContent = `${(file.size / 1024 / 1024).toFixed(2)} MB · 已准备就绪`;
    const reader = new FileReader();
    reader.addEventListener("load", () => {
      preview.src = String(reader.result);
      previewWrap.hidden = false;
    });
    reader.readAsDataURL(file);
  }

  if (input) {
    input.addEventListener("change", () => showFile(input.files[0]));
    ["dragenter", "dragover"].forEach((name) => dropZone.addEventListener(name, (event) => {
      event.preventDefault();
      dropZone.classList.add("dragover");
    }));
    ["dragleave", "drop"].forEach((name) => dropZone.addEventListener(name, (event) => {
      event.preventDefault();
      dropZone.classList.remove("dragover");
    }));
    dropZone.addEventListener("drop", (event) => {
      const file = event.dataTransfer.files[0];
      if (!file) return;
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      showFile(file);
    });
  }

  if (form) {
    form.addEventListener("submit", () => {
      if (!input.files.length) return;
      submit.disabled = true;
      submit.querySelector("span:first-child").textContent = "正在分析…";
    });
  }

  // 从现有只读接口读取告警事件，用 textContent 写入避免 HTML 注入。
  const list = document.getElementById("events-list");
  const count = document.getElementById("event-count");
  if (!list) return;
  fetch("/api/events/", { headers: { Accept: "application/json" } })
    .then((response) => {
      if (!response.ok) throw new Error("告警接口暂不可用");
      return response.json();
    })
    .then((payload) => {
      const events = Array.isArray(payload.events) ? payload.events : [];
      count.textContent = `${events.length} 条`;
      list.replaceChildren();
      if (!events.length) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = "暂无告警记录，上传图片开始检测。";
        list.append(empty);
        return;
      }
      events.forEach((event) => {
        const row = document.createElement("div");
        row.className = "event-row";
        const time = document.createElement("span");
        const parsed = new Date(event.created_at);
        time.textContent = Number.isNaN(parsed.getTime()) ? event.created_at : parsed.toLocaleString("zh-CN", { hour12: false });
        const type = document.createElement("span");
        type.className = "event-type";
        const icon = document.createElement("i");
        icon.className = "mini-alert";
        icon.textContent = "!";
        type.append(icon, document.createTextNode("未戴安全帽"));
        const people = document.createElement("span");
        people.className = "event-count";
        people.textContent = String(event.unsafe_count);
        const status = document.createElement("span");
        status.className = "event-status";
        status.textContent = "待现场复核";
        row.append(time, type, people, status);
        list.append(row);
      });
    })
    .catch(() => {
      count.textContent = "暂不可用";
      list.replaceChildren();
      const empty = document.createElement("div");
      empty.className = "empty-state";
      empty.textContent = "告警记录暂时无法读取。";
      list.append(empty);
    });
});
