// About Us page: scroll reveals and a light parallax. Both are skipped for visitors who prefer reduced motion.
(() => {
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  if (calm.matches) return;

  // Reveals. The .ab-js class is what hides the elements, so a page without this script stays fully visible.
  if ("IntersectionObserver" in window) {
    document.documentElement.classList.add("ab-js");
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("in");
        observer.unobserve(entry.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    document.querySelectorAll(".ab-rv").forEach((element) => observer.observe(element));
  }

  // Parallax: desktop widths only. The full-bleed images are taller than their frames, so they have room to drift.
  const wide = matchMedia("(min-width: 768px)");
  const layers = [
    { el: document.getElementById("abHeroImg"), speed: 0.12, frame: document.querySelector(".ab-hero") },
    { el: document.querySelector(".ab-cta-img"), speed: 0.08, frame: document.querySelector(".ab-cta") },
  ].filter((layer) => layer.el && layer.frame);
  const drift = [...document.querySelectorAll("img[data-parallax]")]
    .filter((img) => !img.classList.contains("ab-cta-img"))
    .map((img) => ({ el: img, speed: Number(img.dataset.parallax), frame: img.parentElement, small: true }));
  const all = [...layers, ...drift];
  if (!all.length) return;

  let waiting = false;
  const update = () => {
    waiting = false;
    const height = innerHeight;
    all.forEach(({ el, speed, frame, small }) => {
      if (!wide.matches) { el.style.transform = ""; return; }
      const box = frame.getBoundingClientRect();
      if (box.bottom < -100 || box.top > height + 100) return;
      // 0 when the frame is centred in the window; moves the image slowly against the scroll
      const offset = (box.top + box.height / 2 - height / 2) * speed;
      const limit = small ? 24 : box.height * 0.07;
      const y = Math.max(-limit, Math.min(limit, offset));
      el.style.transform = `translate3d(0, ${y.toFixed(1)}px, 0)${small ? " scale(1.06)" : ""}`;
    });
  };
  const request = () => { if (!waiting) { waiting = true; requestAnimationFrame(update); } };
  addEventListener("scroll", request, { passive: true });
  addEventListener("resize", request);
  update();
})();
