const toggle = document.getElementById("menuToggle");
const mobile = document.getElementById("mobileNav");
if (toggle && mobile) toggle.addEventListener("click", () => mobile.classList.toggle("open"));
document.querySelectorAll(".flash").forEach((item) => {
  setTimeout(() => { item.style.opacity = "0"; item.style.transition = "opacity .4s"; }, 4500);
});
