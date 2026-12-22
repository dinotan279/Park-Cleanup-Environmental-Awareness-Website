// Waste guide: the sorting quiz.
(() => {
  const play = document.getElementById("quizPlay");
  if (!play) return;

  // [item, icon, right bin, reason]
  const ITEMS = [
    ["Greasy pizza box", "box", "general", "Grease soaks into cardboard and spoils paper recycling. A clean lid can go in blue."],
    ["Soda can", "can", "orange", "Drink cans are metal, so they go in orange. Empty it first."],
    ["Old newspaper", "paper", "blue", "Clean, dry paper goes in the blue bin."],
    ["Glass jam jar", "jar", "brown", "Glass goes in brown. Rinse it and take off the lid."],
    ["Rinsed water bottle", "bottle", "orange", "Clean plastic bottles go in the orange bin."],
    ["Used tissue", "tissue", "general", "Used tissues are dirty and the fibres are too short to recycle."],
    ["Cigarette butt", "butt", "general", "Butts are not recyclable. Put them in general waste, never on the ground."],
    ["Cardboard box", "box", "blue", "Flatten clean cardboard and put it in blue."],
    ["Food tin", "can", "orange", "Tins are metal. Rinse out leftover food first."],
    ["Oily takeaway container", "bottle", "general", "Dirty or oily plastic is usually not accepted. Rinse it if you can, otherwise general waste."],
  ];
  const ROUNDS = 8;

  const byId = (id) => document.getElementById(id);
  const options = [...play.querySelectorAll("[data-bin]")];
  const progress = byId("quizProgress");
  const feedback = byId("quizFeedback");
  const next = byId("quizNext");
  let deck, round, score, finished;

  const shuffle = (list) => {
    const copy = list.slice();
    for (let i = copy.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [copy[i], copy[j]] = [copy[j], copy[i]];
    }
    return copy;
  };

  const showProgress = (done) => {
    progress.setAttribute("aria-valuenow", done);
    progress.firstElementChild.style.width = (done / ROUNDS) * 100 + "%";
  };

  // One bold line, then the explanation.
  const say = (title, text, tone) => {
    const heading = document.createElement("b");
    heading.textContent = title;
    heading.className = tone;
    feedback.replaceChildren(heading, text);
  };

  const showItem = () => {
    const [name, icon] = deck[round];
    byId("quizItem").textContent = name;
    byId("quizIcon").setAttribute("href", "#i-" + icon);
    byId("quizCount").textContent = `Item ${round + 1} of ${ROUNDS}`;
    byId("quizScore").textContent = "Score " + score;
    showProgress(round);
    options.forEach((button) => {
      button.disabled = false;
      button.classList.remove("right", "wrong");
    });
    feedback.replaceChildren();
    next.hidden = true;
  };

  const start = () => {
    deck = shuffle(ITEMS).slice(0, ROUNDS);
    round = 0;
    score = 0;
    finished = false;
    play.hidden = false;
    showItem();
  };

  const answer = (choice) => {
    const [, , right, reason] = deck[round];
    const correct = choice.dataset.bin === right;
    if (correct) score++;
    let rightName = "";
    options.forEach((button) => {
      button.disabled = true;
      if (button.dataset.bin === right) {
        button.classList.add("right");
        rightName = button.dataset.name;
      } else if (button === choice) {
        button.classList.add("wrong");
      }
    });
    byId("quizScore").textContent = "Score " + score;
    showProgress(round + 1);
    say(correct ? "Correct!" : "Not quite. It goes in: " + rightName, reason, correct ? "good" : "bad");
    next.textContent = round + 1 < ROUNDS ? "Next item" : "See score";
    next.hidden = false;
    next.focus();
  };

  const finish = () => {
    finished = true;
    play.hidden = true;
    const message = score === ROUNDS ? "Perfect sorting. You are ready for cleanup day."
      : score >= ROUNDS * 0.6 ? "Nice work. Check the cards above for the ones you missed."
      : "Have another look at the cards above, then try again.";
    say(`You scored ${score} / ${ROUNDS}`, message, "total");
    next.textContent = "Play again";
    next.focus();
  };

  options.forEach((button) => button.addEventListener("click", () => answer(button)));
  next.addEventListener("click", () => {
    if (!finished && ++round === ROUNDS) return finish();
    if (finished) start();
    else showItem();
    options[0].focus();
  });
  start();
})();

// Fade in on scroll, and count up the total. Skipped when the visitor prefers reduced motion.
(() => {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  if (!("IntersectionObserver" in window)) return;

  const countUp = (element) => {
    const finalText = element.dataset.total;
    const end = Number(finalText);
    const decimals = (finalText.split(".")[1] || "").length;
    const start = performance.now();
    const step = (now) => {
      const progress = Math.min(1, Math.max(0, (now - start) / 1100));
      element.textContent = progress < 1 ? (end * (1 - (1 - progress) ** 3)).toFixed(decimals) : finalText;
      if (progress < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      entry.target.classList.add("in");
      entry.target.querySelectorAll("[data-total]").forEach(countUp);
      observer.unobserve(entry.target);
    });
  }, { threshold: 0.15 });

  document.querySelectorAll(".wg-fade").forEach((element, index) => {
    element.classList.add("wg-hidden");
    element.style.transitionDelay = (index % 4) * 70 + "ms";
    observer.observe(element);
  });
})();
