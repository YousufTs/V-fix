(() => {
  const root = document.documentElement;
  const intro = document.getElementById("intro");
  if (!intro || !root.classList.contains("intro-playing")) return;

  const fill = intro.querySelector("[data-intro-fill]");
  const pct = intro.querySelector("[data-intro-pct]");
  const duration = 1800;
  const start = performance.now();

  const finish = () => {
    try { sessionStorage.setItem("vfix-intro", "1"); } catch (e) {}
    intro.classList.add("is-leaving");
    setTimeout(() => root.classList.remove("intro-playing"), 350);
    setTimeout(() => intro.remove(), 1200);
  };

  const tick = (now) => {
    const progress = Math.min((now - start) / duration, 1);
    const value = Math.round((1 - Math.pow(1 - progress, 3)) * 100);
    fill.style.width = `${value}%`;
    pct.textContent = `${value}%`;
    if (progress < 1) requestAnimationFrame(tick);
    else setTimeout(finish, 250);
  };
  requestAnimationFrame(tick);
})();

(() => {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const revealed = document.querySelectorAll("[data-reveal]");
  if (calm || !("IntersectionObserver" in window)) {
    revealed.forEach((el) => el.classList.add("is-visible"));
  } else {
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.2 });
    revealed.forEach((el) => observer.observe(el));
  }

  document.querySelectorAll(".btn-primary").forEach((button) => {
    button.addEventListener("pointermove", (event) => {
      const box = button.getBoundingClientRect();
      button.style.setProperty("--mx", `${event.clientX - box.left}px`);
      button.style.setProperty("--my", `${event.clientY - box.top}px`);
    }, { passive: true });
  });

  document.addEventListener("pointermove", (event) => {
    const card = event.target.closest?.(".result-card");
    if (!card) return;
    const box = card.getBoundingClientRect();
    card.style.setProperty("--cx", `${event.clientX - box.left}px`);
    card.style.setProperty("--cy", `${event.clientY - box.top}px`);
  }, { passive: true });

  const finePointer = window.matchMedia("(pointer: fine)").matches;
  if (!calm && finePointer) {
    const tilt = document.querySelector("[data-tilt]");
    const floaters = document.querySelectorAll("[data-depth]");
    window.addEventListener("pointermove", (event) => {
      const x = event.clientX / window.innerWidth - 0.5;
      const y = event.clientY / window.innerHeight - 0.5;
      floaters.forEach((el) => {
        const depth = Number(el.dataset.depth);
        el.style.transform = `translate3d(${x * depth}px, ${y * depth}px, 0)`;
      });
      if (tilt) tilt.style.transform = `rotateX(${y * -6}deg) rotateY(${x * 8}deg)`;
    }, { passive: true });
  }
})();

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
    const isImage = Boolean(file) && file.type.startsWith("image/");
    objectUrl = isImage ? URL.createObjectURL(file) : null;
    previewImg.src = objectUrl || "";
    previewImg.hidden = !isImage;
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

(() => {
  const form = document.getElementById("search-form");
  const problem = form?.querySelector("textarea[name=problem]");
  if (!problem) return;
  problem.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) return;
    event.preventDefault();
    if (!form.classList.contains("htmx-request")) form.requestSubmit();
  });
})();
