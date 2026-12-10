const form = document.querySelector("form");
const systemDark = matchMedia("(prefers-color-scheme: dark)");

// The previews show the colours you are actually getting.
function paintPreviews() {
  const colours = form.elements.colours.value;
  document.body.classList.toggle("dark", colours === "auto" ? systemDark.matches : colours === "dark");
}

browser.storage.local.get({ shapes: "soft", colours: "auto" }).then((saved) => {
  for (const [name, value] of Object.entries(saved)) form.elements[name].value = value;
  paintPreviews();
});

form.addEventListener("change", (event) => {
  browser.storage.local.set({ [event.target.name]: event.target.value });
  paintPreviews();
});
systemDark.addEventListener("change", paintPreviews);
