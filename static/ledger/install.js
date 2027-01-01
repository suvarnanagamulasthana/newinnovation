const installButton = document.querySelector("#install-app");
const installHelp = document.querySelector("#install-help");
let installPrompt;

if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/service-worker.js").catch((error) => {
      console.error("Could not register the app service worker.", error);
    });
  });
}

if (installButton) {
  const standalone = window.matchMedia("(display-mode: standalone)").matches
    || window.navigator.standalone === true;

  if (standalone) {
    installButton.hidden = true;
  }

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    installPrompt = event;
  });

  installButton.addEventListener("click", async () => {
    if (installPrompt) {
      await installPrompt.prompt();
      installPrompt = null;
      return;
    }

    installHelp.showModal();
  });

  window.addEventListener("appinstalled", () => {
    installButton.hidden = true;
    installPrompt = null;
  });
}
