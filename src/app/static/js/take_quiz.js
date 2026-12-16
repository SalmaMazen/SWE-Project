document.addEventListener("DOMContentLoaded", function () {
  const quizEl = document.getElementById("quiz");
  const questions = Array.from(document.querySelectorAll(".question"));
  if (!quizEl || questions.length === 0) return;   

  const autosaveUrl = quizEl.dataset.autosaveUrl;   
  let remaining = parseInt(quizEl.dataset.remaining, 10);   

  const mapItems = Array.from(document.querySelectorAll(".map-item"));
  const statusEl = document.getElementById("save-status");
  const prevBtn = document.getElementById("prev-btn");
  const nextBtn = document.getElementById("next-btn");
  const form = document.getElementById("submit-form");
  const reviewEl = document.getElementById("review");         
  const reviewList = document.getElementById("review-list");    
  const navButtons = document.querySelector(".nav-buttons");    
  let current = 0;         
  let submitting = false;   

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

  function show(index) {
    if (index < 0 || index >= questions.length) return;
    reviewEl.hidden = true;     
    navButtons.hidden = false;   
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

  function autosave(qEl) {
    const body = {
      question_id: parseInt(qEl.dataset.questionId, 10),
      selected: readAnswer(qEl),
    };
    statusEl.textContent = "Saving...";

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
        if (response.status === 403 || response.status === 409) {
          autoSubmit();
          return;
        }
        throw new Error("Server error " + response.status);
      })
      .catch(function () {
        statusEl.textContent = "Not saved, retrying...";
        setTimeout(function () { autosave(qEl); }, 3000);
      });
  }

  function showReview() {
    updateMap();                 
    reviewList.innerHTML = "";    

    questions.forEach(function (qEl, i) {
      const done = isAnswered(readAnswer(qEl));
      let text = qEl.querySelector(".question-text").textContent.trim();
      if (text.length > 60) text = text.slice(0, 60) + "...";

      const row = document.createElement("button");
      row.type = "button";                      
      row.className = "review-item" + (done ? " answered" : "");
      row.textContent = "Question " + (i + 1) + ": " + text;   

      const status = document.createElement("span");
      status.className = "review-status";
      status.textContent = done ? "Answered" : "Unanswered";
      row.appendChild(status);

      row.addEventListener("click", function () { show(i); });  
      const item = document.createElement("li");
      item.appendChild(row);
      reviewList.appendChild(item);
    });

    questions[current].hidden = true;
    navButtons.hidden = true;
    reviewEl.hidden = false;
  }

  document.getElementById("review-btn").addEventListener("click", showReview);
  document.getElementById("back-btn").addEventListener("click", function () { show(current); });

  questions.forEach(function (qEl) {
    qEl.addEventListener("change", function () {
      updateMap();
      autosave(qEl);
    });
  });

  function autoSubmit() {
    if (submitting) return;
    submitting = true;
    form.submit();
  }

  form.addEventListener("submit", function (event) {
    if (submitting) { event.preventDefault(); return; }   
    const unanswered = updateMap();
    let message = "Answers can't be changed after submitting. Submit now?";
    if (unanswered > 0) {
      message = "You have " + unanswered + " unanswered question(s). " + message;
    }
    if (!confirm(message)) {
      event.preventDefault();   
      return;
    }
    submitting = true;
    document.getElementById("submit-btn").disabled = true;  
  });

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
      autoSubmit();   
      return;
    }
    remaining--;
  }

  show(0);
  updateMap();
  tick();
  const timerId = setInterval(tick, 1000);   
});