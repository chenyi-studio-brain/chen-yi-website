const archive = document.querySelector(".doodle-archive");
const cards = document.querySelectorAll(".doodle-card");

for (const card of cards) {
  const frame = card.querySelector(".doodle-images");
  const slides = [...frame.querySelectorAll("a")];
  if (slides.length < 2) continue;

  const controls = document.createElement("div");
  controls.className = "doodle-controls";
  controls.innerHTML = '<output aria-live="polite"></output><button type="button" aria-label="上一張">←</button><button type="button" aria-label="下一張">→</button>';
  const counter = controls.querySelector("output");
  const [previous, next] = controls.querySelectorAll("button");
  let current = 0;

  function show(index) {
    current = (index + slides.length) % slides.length;
    slides.forEach((slide, position) => { slide.hidden = position !== current; });
    counter.textContent = (current + 1) + " / " + slides.length;
  }

  frame.classList.add("is-carousel");
  frame.append(controls);
  previous.addEventListener("click", () => show(current - 1));
  next.addEventListener("click", () => show(current + 1));
  show(0);
}

if (archive && "ResizeObserver" in window) {
  archive.classList.add("is-masonry");
  const observer = new ResizeObserver(entries => {
    for (const { target } of entries) {
      const rows = Math.ceil(target.getBoundingClientRect().height);
      target.style.gridRowEnd = "span " + Math.max(1, rows);
    }
  });
  archive.querySelectorAll(".doodle-card").forEach(card => observer.observe(card));
}
