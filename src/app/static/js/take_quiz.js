

// Run once the whole page has loaded
document.addEventListener("DOMContentLoaded", function () {
  const quizEl = document.getElementById("quiz");
  const questions = Array.from(document.querySelectorAll(".question"));
  if (!quizEl || questions.length === 0) return;   // nothing to do

  const autosaveUrl = quizEl.dataset.autosaveUrl;   // from data-autosave-url
  let remaining = parseInt(quizEl.dataset.remaining, 10);   // seconds, from the SERVER

  const mapItems = Array.from(document.querySelectorAll(".map-item"));
  const statusEl = document.getElementById("save-status");
  const prevBtn = document.getElementById("prev-btn");
  const nextBtn = document.getElementById("next-btn");
  const form = document.getElementById("submit-form");
  let current = 0;          // index of the question on screen
  let submitting = false;   // true once the form is being sent (stops double submits)

  function readAnswer(qEl) {
    const type = qEl.dataset.type;
    if (type === "mcq" || type === "true_false") {
      const checked = qEl.querySelector("input:checked");
      return checked ? parseInt(checked.value, 10) : null;
    }
    if (type === "multi_select") {
      return Array.from(qEl.querySelectorAll("input:checked"))
                  .map(function (box) { return parseInt(box.value, 10); });
    }
    if (type === "matching") {
      const pairs = {};
      qEl.querySelectorAll("select").forEach(function (sel) {
        if (sel.value) pairs[sel.dataset.leftId] = parseInt(sel.value, 10);
      });
      return pairs;
    }
    return null;
  }

  function isAnswered(value) {
    if (value === null) return false;
    if (Array.isArray(value)) return value.length > 0;
    if (typeof value === "object") return Object.keys(value).length > 0;
    return true;
  }

  // Colour answered questions in the map, update the count,
  // and return how many are still unanswered
  function updateMap() {
    let answered = 0;
    questions.forEach(function (qEl, i) {
      const done = isAnswered(readAnswer(qEl));
      mapItems[i].classList.toggle("answered", done);
      if (done) answered++;
    });
    document.getElementById("answered-count").textContent = answered;
    return questions.length - answered;
  }

  // moving between questions 
  function show(index) {
    if (index < 0 || index >= questions.length) return;
    questions[current].hidden = true;
    mapItems[current].classList.remove("current");
    current = index;
    questions[current].hidden = false;
    mapItems[current].classList.add("current");
    prevBtn.disabled = (current === 0);
    nextBtn.disabled = (current === questions.length - 1);
  }
  prevBtn.addEventListener("click", function () { show(current - 1); });
  nextBtn.addEventListener("click", function () { show(current + 1); });
  mapItems.forEach(function (item, i) {
    item.addEventListener("click", function () { show(i); });
  });

  // autosave (FR-16)
  function autosave(qEl) {
    const body = {
      question_id: parseInt(qEl.dataset.questionId, 10),
      selected: readAnswer(qEl),
    };
    statusEl.textContent = "Saving...";

    // fetch() sends the answer to the server in the background (no page reload)
    fetch(autosaveUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
      .then(function (response) {
        if (response.ok) {
          statusEl.textContent = "All changes saved";
          return;
        }
        // 403 = deadline passed, 409 = already submitted -> finish the attempt
        if (response.status === 403 || response.status === 409) {
          autoSubmit();
          return;
        }
        throw new Error("Server error " + response.status);
      })
      .catch(function () {
        // No internet or server error: say so, and try again in 3 seconds
        statusEl.textContent = "Not saved, retrying...";
        setTimeout(function () { autosave(qEl); }, 3000);
      });
  }

  // "change" fires when a radio/checkbox is picked or a dropdown changes
  questions.forEach(function (qEl) {
    qEl.addEventListener("change", function () {
      updateMap();
      autosave(qEl);
    });
  });

  // Auto-submit (time ran out): no question asked.
  // form.submit() doesn't trigger the "submit" event below, so no confirm box.
  function autoSubmit() {
    if (submitting) return;
    submitting = true;
    form.submit();
  }

  // The student pressed "Submit Quiz" 
  form.addEventListener("submit", function (event) {
    if (submitting) { event.preventDefault(); return; }   // already sending
    const unanswered = updateMap();
    let message = "Answers can't be changed after submitting. Submit now?";
    if (unanswered > 0) {
      message = "You have " + unanswered + " unanswered question(s). " + message;
    }
    if (!confirm(message)) {
      event.preventDefault();   // the student pressed Cancel
      return;
    }
    submitting = true;
    document.getElementById("submit-btn").disabled = true;   // stops double clicks
  });

  // timer (FR-15)
  const timerEl = document.getElementById("timer");
  const warningEl = document.getElementById("time-warning");
  let warned5 = false;
  let warned1 = false;

  function showWarning(text) {
    warningEl.textContent = text;
    warningEl.hidden = false;
  }

  function tick() {
    const minutes = Math.floor(remaining / 60);
    const seconds = remaining % 60;
    timerEl.textContent = "Time Left: " + minutes + ":" + String(seconds).padStart(2, "0");

    if (remaining <= 300 && !warned5) { warned5 = true; showWarning("5 minutes left."); }
    if (remaining <= 60 && !warned1) { warned1 = true; showWarning("1 minute left!"); }

    if (remaining <= 0) {
      clearInterval(timerId);
      autoSubmit();   // the server will mark it "auto_submitted"
      return;
    }
    remaining--;
  }

  show(0);
  updateMap();
  tick();
  const timerId = setInterval(tick, 1000);   // run tick() every 1000 ms (1 second)
});