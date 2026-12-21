// Home page photo strip: plays slowly by itself; the mouse, finger or orange bar take over.
(() => {
  const strip = document.getElementById("photoStrip");
  if (!strip) return;
  const rail = document.getElementById("photoRail");
  const bar = rail.querySelector("i");
  const play = document.getElementById("photoPlay");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const max = () => strip.scrollWidth - strip.clientWidth;
  const clamp = (value) => Math.min(1, Math.max(0, value));

  const ICON_PAUSE = '<svg viewBox="0 0 16 16" aria-hidden="true"><rect x="3" y="2" width="3.5" height="12" rx="1"/><rect x="9.5" y="2" width="3.5" height="12" rx="1"/></svg>';
  const ICON_PLAY = '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M4 2.2v11.6a.8.8 0 0 0 1.2.7l9-5.8a.8.8 0 0 0 0-1.4l-9-5.8A.8.8 0 0 0 4 2.2z"/></svg>';
  const SPEED = 25; // autoplay, pixels a second

  let paused = calm.matches; // reduced motion: start paused
  let position = 0, target = null, last = performance.now();
  let holdUntil = 0, waitUntil = 0, rewinding = false;
  let inside = false, touching = false, grab = null;

  if (!matchMedia("(hover: hover)").matches) {
    document.getElementById("photoHint").textContent = "Plays slowly by itself. Swipe the photos to browse";
  }
  const showButton = () => {
    play.innerHTML = paused ? ICON_PLAY : ICON_PAUSE;
    play.setAttribute("aria-label", paused ? "Play slideshow" : "Pause slideshow");
    play.title = paused ? "Play" : "Pause";
  };
  play.addEventListener("click", () => { paused = !paused; showButton(); });
  showButton();

  // Autoplay carries on 3 seconds after the visitor stops.
  const hold = () => { holdUntil = performance.now() + 3000; rewinding = false; waitUntil = 0; };
  const focused = () => strip.matches(":focus-visible") || strip.querySelector(":focus-visible")
    || bar.matches(":focus-visible");

  const frame = (now) => {
    const seconds = Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    if (target !== null) {
      // Follow the mouse: ease 6% of the way, never more than 12px a frame.
      position += Math.max(-12, Math.min(12, (target - position) * 0.06));
      if (Math.abs(target - position) < 0.5) { position = target; target = null; }
      strip.scrollLeft = position;
    } else if (!paused && !inside && !touching && grab === null && !focused() && now > holdUntil && max() > 0) {
      if (now > waitUntil) {
        if (rewinding) { // glide back to the start
          position -= position * 0.04;
          if (position < 1) { position = 0; rewinding = false; waitUntil = now + 1500; }
        } else {
          position = Math.min(max(), position + SPEED * seconds);
          if (position >= max() - 0.5) { rewinding = true; waitUntil = now + 2500; }
        }
        strip.scrollLeft = position;
      }
    } else {
      position = strip.scrollLeft;
    }
    requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);

  strip.addEventListener("pointermove", (event) => {
    if (event.pointerType !== "mouse") return; // fingers swipe normally
    inside = true;
    hold();
    const box = strip.getBoundingClientRect();
    // The outer 10% on each side already reaches the first or last photo.
    const goal = clamp(((event.clientX - box.left) / box.width - 0.1) / 0.8) * max();
    if (calm.matches) strip.scrollLeft = goal;
    else target = goal;
  });
  strip.addEventListener("pointerenter", (event) => { if (event.pointerType === "mouse") inside = true; });
  strip.addEventListener("pointerleave", (event) => {
    if (event.pointerType !== "mouse") return;
    inside = false;
    hold();
  });
  const touch = (down) => () => { touching = down; target = null; hold(); };
  strip.addEventListener("touchstart", touch(true), { passive: true });
  strip.addEventListener("touchend", touch(false), { passive: true });
  strip.addEventListener("touchcancel", touch(false), { passive: true });
  strip.addEventListener("wheel", () => { target = null; hold(); }, { passive: true });
  strip.addEventListener("focusout", hold);
  bar.addEventListener("blur", hold);

  const update = () => {
    rail.hidden = max() <= 0;
    const done = max() > 0 ? clamp(strip.scrollLeft / max()) : 0;
    bar.style.width = (strip.clientWidth / strip.scrollWidth) * 100 + "%";
    bar.style.left = `calc((100% - ${bar.offsetWidth}px) * ${done})`;
    bar.setAttribute("aria-valuenow", Math.round(done * 100));
  };
  // Drag the orange handle, or press anywhere on the bar to jump there.
  const dragTo = (x) => {
    const box = rail.getBoundingClientRect();
    target = null;
    hold();
    strip.scrollLeft = clamp((x - grab - box.left) / (box.width - bar.offsetWidth)) * max();
  };
  rail.addEventListener("pointerdown", (event) => {
    if (event.button) return;
    event.preventDefault();
    grab = event.target === bar ? event.clientX - bar.getBoundingClientRect().left : bar.offsetWidth / 2;
    rail.setPointerCapture(event.pointerId);
    dragTo(event.clientX);
  });
  rail.addEventListener("pointermove", (event) => { if (grab !== null) dragTo(event.clientX); });
  const drop = () => { grab = null; hold(); };
  rail.addEventListener("pointerup", drop);
  rail.addEventListener("pointercancel", drop);
  bar.addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    event.preventDefault();
    target = null;
    hold();
    strip.scrollBy({ left: step * strip.clientWidth * 0.5, behavior: calm.matches ? "auto" : "smooth" });
  });

  strip.addEventListener("scroll", update, { passive: true });
  addEventListener("resize", update);
  update();
})();

// Record form: add an area without reloading, so typed values and chosen photos stay.
(() => {
  const form = document.getElementById("areaForm");
  const select = document.getElementById("area_id");
  if (!form || !select) return; // with no areas yet there is nothing to lose: submit normally
  const input = form.querySelector("#name");
  const button = form.querySelector("button");
  const status = form.querySelector("#areaStatus");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    button.disabled = true;
    status.textContent = "Adding area...";
    try {
      const response = await fetch(form.action, {
        method: "POST", body: new FormData(form), headers: { Accept: "application/json" },
      });
      const result = await response.json();
      if (!response.ok) {
        status.textContent = result.error;
        return;
      }
      select.add(new Option(result.name, result.id, true, true));
      input.value = "";
      status.textContent = `${result.name} added and selected.`;
    } catch {
      status.textContent = "Could not add the area. Check your connection, or that you are still logged in.";
    } finally {
      button.disabled = false;
    }
  });
})();

// Count-up and fade-in. Does nothing when the visitor prefers reduced motion.
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  document.querySelectorAll("[data-count]").forEach((element) => {
    const finalText = element.textContent;
    const end = Number(finalText);
    if (!Number.isFinite(end)) return; // for example "-"
    const decimals = (finalText.split(".")[1] || "").length;
    const start = performance.now();

    const step = (now) => {
      const progress = Math.min(1, Math.max(0, (now - start) / 1100));
      const eased = 1 - Math.pow(1 - progress, 3);
      element.textContent = progress < 1 ? (end * eased).toFixed(decimals) : finalText;
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });

  if (!("IntersectionObserver" in window)) return;
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("in");
      observer.unobserve(entry.target);
    });
  });
  document.querySelectorAll("main .card, main .stats").forEach((element) => {
    element.classList.add("reveal");
    observer.observe(element);
  });
})();

// Navbar highlight: arriving from another page, it starts on that page's link and slides to this one.
(() => {
  const row = document.getElementById("navRow");
  if (!row) return;
  const links = [...row.querySelectorAll("a")];
  const current = links.find((link) => link.hasAttribute("aria-current"));
  if (!current) return;
  const previous = links.find((link) => link.getAttribute("href") === sessionStorage.getItem("nav-last"));
  sessionStorage.setItem("nav-last", current.getAttribute("href"));

  const pill = document.createElement("span");
  pill.className = "nav-pill";
  pill.setAttribute("aria-hidden", "true");
  row.append(pill);
  row.classList.add("sliding");

  let target = previous || current;
  const place = () => {
    links.forEach((link) => link.classList.toggle("on", link === target));
    pill.style.width = `${target.offsetWidth}px`;
    pill.style.translate = `${target.offsetLeft}px`;
  };

  document.fonts.ready.then(() => {
    place();
    pill.getBoundingClientRect(); // settle at the start before turning the animation on
    if (!matchMedia("(prefers-reduced-motion: reduce)").matches) pill.classList.add("moving");
    target = current;
    place();
    new ResizeObserver(place).observe(row);
  });
})();
