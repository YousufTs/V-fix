(() => {
  const input = document.getElementById("photo");
  const zone = document.getElementById("dropzone");
  const result = document.getElementById("result");
  if (!input || !zone) return;

  const empty = zone.querySelector("[data-empty]");
  const preview = zone.querySelector("[data-preview]");
  const previewImg = preview.querySelector("img");
  const fileName = preview.querySelector("[data-filename]");
  let objectUrl = null;

  const showFile = (file) => {
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = file ? URL.createObjectURL(file) : null;
    previewImg.src = objectUrl || "";
    fileName.textContent = file ? file.name : "";
    empty.hidden = Boolean(file);
    preview.hidden = !file;
  };

  input.addEventListener("change", () => showFile(input.files[0]));

  zone.querySelector("[data-remove]").addEventListener("click", (event) => {
    event.preventDefault();
    input.value = "";
    showFile(null);
  });

  ["dragenter", "dragover"].forEach((type) =>
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      zone.classList.add("is-dragover");
    })
  );
  ["dragleave", "drop"].forEach((type) =>
    zone.addEventListener(type, (event) => {
      event.preventDefault();
      zone.classList.remove("is-dragover");
    })
  );
  zone.addEventListener("drop", (event) => {
    const file = event.dataTransfer.files[0];
    if (!file || !file.type.startsWith("image/")) return;
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    showFile(file);
  });

  document.body.addEventListener("htmx:beforeRequest", (event) => {
    if (event.detail.elt.id === "search-form") result.innerHTML = "";
  });
  document.body.addEventListener("htmx:afterSwap", (event) => {
    if (event.detail.target === result) {
      result.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });
})();
