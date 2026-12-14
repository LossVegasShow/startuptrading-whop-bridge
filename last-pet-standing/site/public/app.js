// Fills the page from config.js and cast.js, and sends the two forms.
(function () {
  "use strict";

  const config = window.LPS || {};
  const cast = window.LPS_CAST || [];
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

  // --- Links, schedule, footer -------------------------------------------------
  const PLATFORMS = [
    ["youtube", "YouTube"], ["tiktok", "TikTok"], ["instagram", "Instagram"],
    ["facebook", "Facebook"], ["x", "X"],
  ];
  const links = config.links || {};
  const platformBox = $("[data-platforms]");
  let shown = 0;
  for (const [key, label] of PLATFORMS) {
    if (!links[key]) continue;
    const a = document.createElement("a");
    a.className = `platform ${key}`;
    a.href = links[key];
    a.target = "_blank";
    a.rel = "noopener";
    a.textContent = label;
    platformBox.append(a);
    shown++;
  }
  if (!shown) $("[data-platforms-soon]").hidden = false;

  if (config.latestEpisodeUrl) {
    for (const a of $$("[data-latest]")) {
      a.href = config.latestEpisodeUrl;
      a.target = "_blank";
      a.rel = "noopener";
    }
  }
  if (config.schedule) $("[data-schedule]").textContent = config.schedule;
  if (config.votingCloses) $("[data-voting-closes]").textContent = config.votingCloses;
  if (config.contactEmail) {
    $("[data-contact]").hidden = false;
    $("[data-contact-link]").href = `mailto:${config.contactEmail}`;
  }

  // --- Cast ---------------------------------------------------------------------
  const castBox = $("[data-cast]");
  for (const pet of cast) {
    const card = document.createElement("article");
    card.className = "pet";
    card.style.setProperty("--c", pet.color || "");
    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = pet.emoji || "🐾";
    if (config.castImages) {
      const img = new Image();
      img.className = "photo";
      img.alt = pet.name;
      img.loading = "lazy";
      img.src = `/img/cast/${pet.id}.jpg`;
      img.onerror = () => img.replaceWith(avatar);
      card.append(img);
    } else {
      card.append(avatar);
    }
    const h = document.createElement("h3");
    h.textContent = `${pet.name} ${config.castImages ? pet.emoji || "" : ""}`.trim();
    const what = document.createElement("p");
    what.className = "what";
    what.textContent = pet.species;
    const arch = document.createElement("p");
    arch.className = "arch";
    arch.textContent = pet.archetype;
    const gag = document.createElement("p");
    gag.className = "gag";
    gag.textContent = pet.gag;
    card.append(h, what, arch, gag);
    castBox.append(card);
  }

  // --- Photos: shrink in the browser so uploads are fast and small --------------
  const MAX_SIDE = 1280;
  const MAX_PHOTOS = 3;
  const OK_TYPES = ["image/jpeg", "image/png", "image/webp"];

  async function shrink(file) {
    try {
      const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
      const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height));
      const w = Math.max(1, Math.round(bitmap.width * scale));
      const h = Math.max(1, Math.round(bitmap.height * scale));
      const canvas = document.createElement("canvas");
      canvas.width = w;
      canvas.height = h;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#fff"; // transparent PNGs get a white background, not black
      ctx.fillRect(0, 0, w, h);
      ctx.drawImage(bitmap, 0, 0, w, h);
      if (bitmap.close) bitmap.close();
      const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
      if (blob) {
        const name = (file.name || "photo").replace(/\.[^.]+$/, "") + ".jpg";
        return new File([blob], name, { type: "image/jpeg" });
      }
    } catch (err) {
      // The browser can't read this format (for example HEIC on a desktop). Send it as it is.
    }
    return file;
  }

  const photoInput = $("#photos");
  const previews = $("[data-previews]");
  photoInput.addEventListener("change", () => {
    previews.replaceChildren();
    for (const file of [...photoInput.files].slice(0, MAX_PHOTOS)) {
      const img = document.createElement("img");
      img.alt = "";
      img.src = URL.createObjectURL(file);
      img.onload = () => URL.revokeObjectURL(img.src);
      img.onerror = () => img.remove();
      previews.append(img);
    }
  });

  // --- Audition form ----------------------------------------------------------------
  const form = $("#audition-form");
  const status = $("[data-status]");
  const done = $("[data-done]");

  function say(el, message, kind) {
    el.textContent = message;
    el.className = `status ${kind || ""}`;
  }

  function firstProblem() {
    const required = [
      ["pet_name", "Please add your pet's name."],
      ["species", "Please say what kind of pet it is."],
      ["personality", "Please describe your pet's personality in a line."],
      ["owner_name", "Please add your first name."],
    ];
    for (const [name, message] of required) {
      if (!form.elements[name].value.trim()) return [form.elements[name], message];
    }
    const email = form.elements.email;
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email.value.trim())) return [email, "Please check your email address."];
    if (!photoInput.files.length) return [photoInput, "Please add at least one photo of your pet."];
    if (photoInput.files.length > MAX_PHOTOS) return [photoInput, `Please choose at most ${MAX_PHOTOS} photos.`];
    if (!form.elements.consent_owner.checked || !form.elements.consent_likeness.checked) {
      return [form.elements.consent_owner, "Please tick both boxes so we can use your pet in the show."];
    }
    return null;
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const problem = firstProblem();
    if (problem) {
      say(status, problem[1], "error");
      problem[0].focus();
      return;
    }

    const button = $("button[type=submit]", form);
    button.disabled = true;
    say(status, "Getting the photos ready…");

    try {
      const data = new FormData(form);
      data.delete("photos");
      for (const file of [...photoInput.files].slice(0, MAX_PHOTOS)) {
        const small = await shrink(file);
        if (!OK_TYPES.includes(small.type)) {
          throw new Error("We can't read one of those photos. Please choose a JPG or PNG instead.");
        }
        data.append("photos", small);
      }
      say(status, "Sending your audition…");
      const response = await fetch("/api/audition", { method: "POST", body: data });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || !result.ok) throw new Error(result.error || "Something went wrong. Please try again.");
      showDone(result.id, form.elements.pet_name.value.trim(), form.elements.email.value.trim());
    } catch (err) {
      say(status, err.message || "Something went wrong. Please try again.", "error");
    } finally {
      button.disabled = false;
    }
  });

  function showDone(id, petName, email) {
    for (const el of $$("[data-done-pet]")) el.textContent = petName || "Your pet";
    $("[data-done-id]").textContent = id;
    const cameo = config.cameo || {};
    if (cameo.stripeLink) {
      const url = new URL(cameo.stripeLink);
      url.searchParams.set("client_reference_id", id);
      if (email) url.searchParams.set("prefilled_email", email);
      $("[data-cameo-link]").href = url.toString();
      $("[data-cameo-price]").textContent = cameo.price || "$19";
      $("[data-cameo-days]").textContent = String(cameo.airsWithinDays || 30);
      $("[data-upsell]").hidden = false;
    }
    form.hidden = true;
    done.hidden = false;
    done.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  $("[data-again]").addEventListener("click", () => {
    for (const name of ["pet_name", "species", "personality"]) form.elements[name].value = "";
    photoInput.value = "";
    previews.replaceChildren();
    form.elements.consent_owner.checked = false;
    form.elements.consent_likeness.checked = false;
    say(status, "");
    done.hidden = true;
    form.hidden = false;
    form.elements.pet_name.focus();
  });

  // --- Email alerts -----------------------------------------------------------------
  const alertsForm = $("#alerts-form");
  const alertsStatus = $("[data-alerts-status]");
  alertsForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const email = alertsForm.elements.email.value.trim();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
      say(alertsStatus, "Please check your email address.", "error");
      return;
    }
    const button = $("button", alertsForm);
    button.disabled = true;
    try {
      const response = await fetch("/api/subscribe", { method: "POST", body: new FormData(alertsForm) });
      const result = await response.json().catch(() => ({}));
      if (!response.ok || !result.ok) throw new Error(result.error || "Something went wrong. Please try again.");
      say(alertsStatus, "You're on the list. See you at the next vote!", "ok");
      alertsForm.reset();
    } catch (err) {
      say(alertsStatus, err.message, "error");
    } finally {
      button.disabled = false;
    }
  });
})();
