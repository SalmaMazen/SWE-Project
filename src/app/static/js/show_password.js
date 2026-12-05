document.querySelectorAll(".show-password").forEach(function (button) {
  var input = document.getElementById(button.dataset.target);

  button.addEventListener("click", function () {
    var hidden = input.type === "password";      
    input.type = hidden ? "text" : "password";    
    button.textContent = hidden ? "Hide" : "Show"; 
  });
});