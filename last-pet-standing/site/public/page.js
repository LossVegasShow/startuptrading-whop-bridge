// Fills the contact email and cameo days on the terms and thanks pages from config.js.
(function () {
  "use strict";
  const config = window.LPS || {};
  const days = String((config.cameo && config.cameo.airsWithinDays) || 30);
  for (const el of document.querySelectorAll("[data-cameo-days]")) el.textContent = days;
  if (config.contactEmail) {
    for (const el of document.querySelectorAll("[data-contact-line]")) {
      const a = document.createElement("a");
      a.href = `mailto:${config.contactEmail}`;
      a.textContent = config.contactEmail;
      el.replaceChildren("at ", a);
    }
  }
})();
