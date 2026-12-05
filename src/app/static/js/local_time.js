document.querySelectorAll("time.local-time").forEach(function (el) {
  var date = new Date(el.getAttribute("datetime"));
  if (isNaN(date)) return;   

  el.textContent = date.toLocaleString("en-GB", {
    day: "2-digit", month: "short", year: "numeric",
    hour: "2-digit", minute: "2-digit", hour12: false
  });
});