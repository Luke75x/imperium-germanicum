/* Imperium Germanicum – Seitenlogik (ohne Abhängigkeiten) */
(function () {
  "use strict";

  var doc = document.documentElement;
  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  /* ---------- Kopfbereich & mobiles Menü ---------- */

  var lang = doc.getAttribute("lang") === "en" ? "en" : "de";
  var TX = {
    de: { menu: "Menü", close: "Schließen", image: "Bildansicht", prev: "Vorheriges Bild", next: "Nächstes Bild", orig: "Original öffnen",
          missing: "Bitte fülle dieses Feld aus.", mismatch: "Bitte gib eine gültige E-Mail-Adresse ein.",
          sent: "Vielen Dank! Deine Nachricht wurde gesendet.",
          failed: "Die Nachricht konnte nicht gesendet werden. Bitte schreibe uns direkt per E-Mail.",
          conn: "Die Verbindung ist fehlgeschlagen. Bitte versuche es erneut oder schreibe uns direkt per E-Mail.",
          errq: "Die Nachricht konnte nicht gesendet werden. Bitte prüfe deine Eingaben oder schreibe uns direkt per E-Mail.",
          toLight: "Zum hellen Design wechseln", toDark: "Zum dunklen Design wechseln",
          login: "Anmelden", profile: "Mein Profil", docs: "Meine Dokumente", geld: "Konto & Geld", amt: "Amtsseite", logout: "Abmelden", account: "Konto" },
    en: { menu: "Menu", close: "Close", image: "Image view", prev: "Previous image", next: "Next image", orig: "Open original",
          missing: "Please fill in this field.", mismatch: "Please enter a valid email address.",
          sent: "Thank you! Your message has been sent.",
          failed: "The message could not be sent. Please write to us directly by email.",
          conn: "The connection failed. Please try again or write to us directly by email.",
          errq: "The message could not be sent. Please check your entries or write to us directly by email.",
          toLight: "Switch to light design", toDark: "Switch to dark design",
          login: "Sign in", profile: "My profile", docs: "My documents", geld: "Account & money", amt: "Official portal", logout: "Sign out", account: "Account" }
  }[lang];

  /* ---------- Farbschema ---------- */

  var themeBtn = $(".theme-toggle");
  if (themeBtn) {
    var applyThemeLabel = function () {
      themeBtn.setAttribute("aria-label", doc.getAttribute("data-theme") === "dark" ? TX.toLight : TX.toDark);
    };
    applyThemeLabel();
    themeBtn.addEventListener("click", function () {
      var next = doc.getAttribute("data-theme") === "dark" ? "light" : "dark";
      doc.setAttribute("data-theme", next);
      try { localStorage.setItem("ig-theme", next); } catch (e) {}
      applyThemeLabel();
    });
  }

  /* ---------- Anmeldung & Profilmenü (Status kommt vom Dienst unter /anmelden/status) ---------- */

  var tools = $(".topbar-tools");
  if (tools && window.fetch) {
    var konto = document.createElement("div");
    konto.className = "konto";
    var trenner = document.createElement("span");   // Konto steht ganz rechts, abgesetzt von Sprache und Design
    trenner.className = "trenner";
    trenner.setAttribute("aria-hidden", "true");
    tools.appendChild(trenner);
    tools.appendChild(konto);
    var el = function (tag, attrs, text) {
      var e = document.createElement(tag);
      for (var k in attrs) { if (Object.prototype.hasOwnProperty.call(attrs, k)) e.setAttribute(k, attrs[k]); }
      if (text) e.textContent = text;
      return e;
    };
    var USER_SVG = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="8" cy="5.5" r="2.8"/><path d="M2.5 14c.6-2.9 2.9-4.5 5.5-4.5s4.9 1.6 5.5 4.5"/></svg>';
    fetch("/anmelden/status", { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (!d) return;
        if (!d.angemeldet) {
          var a = el("a", { href: "/anmelden/?weiter=" + encodeURIComponent(location.pathname), "class": "konto-anmelden" });
          a.innerHTML = USER_SVG;
          a.appendChild(el("span", { "class": "lbl" }, TX.login));
          konto.appendChild(a);
          return;
        }
        var btn = el("button", { type: "button", "class": "konto-knopf", "aria-expanded": "false", "aria-haspopup": "true", "aria-controls": "konto-menue" });
        var teile = String(d.name || "?").trim().split(/\s+/);
        btn.appendChild(el("span", { "class": "konto-initialen", "aria-hidden": "true" },
          (teile[0].charAt(0) + (teile.length > 1 ? teile[teile.length - 1].charAt(0) : "")).toUpperCase()));
        btn.appendChild(el("span", { "class": "konto-name" }, d.name));
        btn.insertAdjacentHTML("beforeend", '<svg class="pfeil" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>');
        var menue = el("div", { "class": "konto-menue", id: "konto-menue", hidden: "" });
        var kopf = el("div", { "class": "konto-menue-kopf" });   // nur am Handy sichtbar, wo der Name im Knopf fehlt
        kopf.appendChild(el("strong", {}, d.name));
        menue.appendChild(kopf);
        btn.setAttribute("aria-label", TX.account + ": " + d.name);
        var eintrag = function (href, text) { menue.appendChild(el("a", { href: href }, text)); };
        eintrag("/profil/", TX.profile);
        eintrag("/profil/dokumente/", TX.docs);
        eintrag("/schatzamt/", TX.geld);
        if (d.amt) eintrag("/informationen/die-reichsbehoerden/intern/", TX.amt);
        var f = el("form", { method: "post", action: "/abmelden/" });
        f.appendChild(el("input", { type: "hidden", name: "csrf", value: d.csrf }));
        f.appendChild(el("input", { type: "hidden", name: "weiter", value: location.pathname.indexOf("/profil/") === 0 ? "/" : location.pathname }));
        f.appendChild(el("button", { type: "submit" }, TX.logout));
        menue.appendChild(f);
        konto.appendChild(btn);
        konto.appendChild(menue);
        var zu = function () { menue.hidden = true; btn.setAttribute("aria-expanded", "false"); };
        btn.addEventListener("click", function (e) {
          e.stopPropagation();
          var auf = menue.hidden;
          menue.hidden = !auf;
          btn.setAttribute("aria-expanded", String(auf));
        });
        document.addEventListener("click", function (e) { if (!konto.contains(e.target)) zu(); });
        document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !menue.hidden) { zu(); btn.focus(); } });
      })
      .catch(function () {});
  }

  var header = $(".site-header");
  var menuBtn = $(".menu-button");
  var onScroll = function () {
    // „angeheftet“, sobald die Kopfzeile an ihrer sticky-Position klebt (Desktop: Wappenkopf ist hinausgerollt)
    var stuck = window.scrollY > 38;
    if (header) stuck = header.getBoundingClientRect().top <= (parseFloat(getComputedStyle(header).top) || 0) + 0.5 && window.scrollY > 0;
    document.body.classList.toggle("is-scrolled", stuck);
  };
  window.addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  if (menuBtn) {
    menuBtn.addEventListener("click", function () {
      var open = document.body.classList.toggle("menu-open");
      menuBtn.setAttribute("aria-expanded", String(open));
      menuBtn.querySelector(".menu-label").textContent = open ? TX.close : TX.menu;
    });
  }

  $$(".nav-toggle-sub").forEach(function (btn) {
    var li = btn.closest(".has-sub");
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = li.classList.toggle("open");
      btn.setAttribute("aria-expanded", String(open));
    });
  });
  /* „Websites des Reiches“ oben rechts */
  $$(".drop-toggle").forEach(function (btn) {
    var li = btn.closest(".has-drop");
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      btn.setAttribute("aria-expanded", String(li.classList.toggle("open")));
    });
  });
  document.addEventListener("click", function (e) {
    $$(".has-drop.open").forEach(function (li) {
      if (!li.contains(e.target)) { li.classList.remove("open"); li.querySelector(".drop-toggle").setAttribute("aria-expanded", "false"); }
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    $$(".has-drop.open").forEach(function (li) {
      li.classList.remove("open");
      var b = li.querySelector(".drop-toggle");
      b.setAttribute("aria-expanded", "false");
      b.focus();
    });
  });

  document.addEventListener("click", function (e) {
    $$(".has-sub.open").forEach(function (li) {
      if (!li.contains(e.target)) {
        li.classList.remove("open");
        li.querySelector(".nav-toggle-sub").setAttribute("aria-expanded", "false");
      }
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    $$(".has-sub.open").forEach(function (li) {
      li.classList.remove("open");
      var b = li.querySelector(".nav-toggle-sub");
      b.setAttribute("aria-expanded", "false");
      b.focus();
    });
    if (document.body.classList.contains("menu-open") && menuBtn) menuBtn.click();
  });

  /* ---------- Einblenden beim Scrollen ---------- */

  var reveals = $$(".reveal");
  if ("IntersectionObserver" in window && reveals.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    reveals.forEach(function (el) { io.observe(el); });
  } else {
    reveals.forEach(function (el) { el.classList.add("in"); });
  }

  /* ---------- Lightbox ---------- */

  var links = $$("[data-lightbox]");
  if (links.length) {
    var box = document.createElement("div");
    box.className = "lightbox";
    box.hidden = true;
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    box.setAttribute("aria-label", TX.image);
    box.innerHTML =
      '<div class="lb-bar"><span class="lb-count" aria-live="polite"></span>' +
      '<div class="lb-tools"><a class="lb-orig" href="#" target="_blank" rel="noopener">' + TX.orig + '</a>' +
      '<button class="lb-btn lb-close" type="button" aria-label="' + TX.close + '"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M3 3l10 10M13 3L3 13"/></svg></button></div></div>' +
      '<div class="lb-stage"><button class="lb-btn lb-prev" type="button" aria-label="' + TX.prev + '"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M10 3L5 8l5 5"/></svg></button>' +
      '<img alt="">' +
      '<button class="lb-btn lb-next" type="button" aria-label="' + TX.next + '"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 3l5 5-5 5"/></svg></button></div>' +
      '<div class="lb-caption"></div>';
    document.body.appendChild(box);

    var lbImg = $("img", box), lbCap = $(".lb-caption", box), lbCount = $(".lb-count", box), lbOrig = $(".lb-orig", box);
    var prevBtn = $(".lb-prev", box), nextBtn = $(".lb-next", box);
    var group = [], index = 0, opener = null;

    var visible = function (el) { return el.offsetParent !== null; };

    var show = function (i) {
      index = (i + group.length) % group.length;
      var a = group[index];
      lbImg.src = a.getAttribute("data-full") || a.href;
      var cap = a.getAttribute("data-caption") || "";
      lbImg.alt = cap;
      lbCap.textContent = cap;
      lbOrig.href = a.href;
      lbCount.textContent = group.length > 1 ? (index + 1) + " / " + group.length : "";
      prevBtn.hidden = nextBtn.hidden = group.length < 2;
    };

    var open = function (a) {
      var name = a.getAttribute("data-gallery");
      group = name ? links.filter(function (l) { return l.getAttribute("data-gallery") === name && visible(l); }) : [a];
      if (!group.length) group = [a];
      opener = a;
      show(group.indexOf(a));
      box.hidden = false;
      doc.style.overflow = "hidden";
      $(".lb-close", box).focus();
    };

    var close = function () {
      box.hidden = true;
      lbImg.removeAttribute("src");
      doc.style.overflow = "";
      if (opener) opener.focus();
    };

    links.forEach(function (a) {
      a.addEventListener("click", function (e) {
        if (e.metaKey || e.ctrlKey || e.shiftKey) return;
        e.preventDefault();
        open(a);
      });
    });
    $(".lb-close", box).addEventListener("click", close);
    prevBtn.addEventListener("click", function () { show(index - 1); });
    nextBtn.addEventListener("click", function () { show(index + 1); });
    box.addEventListener("click", function (e) {
      if (e.target === box || e.target.classList.contains("lb-stage")) close();
    });
    document.addEventListener("keydown", function (e) {
      if (box.hidden) return;
      if (e.key === "Escape") close();
      else if (e.key === "ArrowLeft") show(index - 1);
      else if (e.key === "ArrowRight") show(index + 1);
      else if (e.key === "Tab") {
        var f = $$("button:not([hidden]), a[href]", box);
        var first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    });
    var touchX = null;
    box.addEventListener("touchstart", function (e) { touchX = e.touches[0].clientX; }, { passive: true });
    box.addEventListener("touchend", function (e) {
      if (touchX === null) return;
      var dx = e.changedTouches[0].clientX - touchX;
      if (Math.abs(dx) > 50) show(index + (dx < 0 ? 1 : -1));
      touchX = null;
    });
  }

  /* ---------- Charta: Inhaltsverzeichnis, Lesefortschritt, Druck ---------- */

  var progress = $(".progress");
  var article = $("[data-progress]");
  if (article && progress) {
    var tocLinks = $$(".toc a");
    var sections = tocLinks.map(function (a) { return $(a.getAttribute("href")); });
    var tick = function () {
      var r = article.getBoundingClientRect();
      var total = r.height - window.innerHeight;
      var p = total > 0 ? Math.min(1, Math.max(0, -r.top / total)) : 1;
      progress.style.transform = "scaleX(" + p + ")";
      var active = 0;
      sections.forEach(function (s, i) { if (s && s.getBoundingClientRect().top < 160) active = i; });
      tocLinks.forEach(function (a, i) { a.classList.toggle("active", i === active); });
    };
    window.addEventListener("scroll", tick, { passive: true });
    window.addEventListener("resize", tick);
    tick();
  }
  $$("[data-print]").forEach(function (b) { b.addEventListener("click", function () { window.print(); }); });

  /* ---------- Filter (Etiketten-Guide & Erlasse) ---------- */

  var guideSearch = $("[data-guide-search]");
  var guideTabs = $$("[data-filter]");
  if (guideTabs.length) {
    var groups = $$("[data-group]");
    var noResults = $("[data-no-results]");
    var current = "alle";
    var applyGuide = function () {
      var q = (guideSearch && guideSearch.value || "").trim().toLowerCase();
      var hits = 0;
      groups.forEach(function (g) {
        var inCat = current === "alle" || g.getAttribute("data-group") === current;
        var cards = $$(".title-card", g);
        if (!cards.length) { g.hidden = !inCat || q !== ""; return; }
        var any = false;
        cards.forEach(function (c) {
          var match = !q || c.getAttribute("data-search").indexOf(q) !== -1;
          c.hidden = !match;
          if (match) any = true;
        });
        g.hidden = !inCat || !any;
        if (!g.hidden) hits++;
      });
      if (noResults) noResults.hidden = hits > 0;
    };
    guideTabs.forEach(function (b) {
      b.addEventListener("click", function () {
        current = b.getAttribute("data-filter");
        guideTabs.forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        applyGuide();
      });
    });
    if (guideSearch) guideSearch.addEventListener("input", applyGuide);
  }

  var docTabs = $$("[data-doc-filter]");
  if (docTabs.length) {
    var docs = $$("[data-issuer]");
    docTabs.forEach(function (b) {
      b.addEventListener("click", function () {
        var f = b.getAttribute("data-doc-filter");
        docTabs.forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        docs.forEach(function (d) { d.hidden = f !== "alle" && d.getAttribute("data-issuer").split("|").indexOf(f) < 0; });
      });
    });
  }

  /* ---------- Formulare ---------- */

  $$("[data-ts]").forEach(function (i) { i.value = String(Math.floor(Date.now() / 1000)); });

  var messages = {
    valueMissing: TX.missing,
    typeMismatch: TX.mismatch
  };

  var validate = function (form) {
    var ok = true;
    $$("input[required], textarea[required], input[type=email]", form).forEach(function (el) {
      var field = el.closest(".field");
      if (!field) return;
      var err = $(".error", field);
      if (err) err.remove();
      field.classList.remove("invalid");
      el.removeAttribute("aria-invalid");
      if (el.value.trim() === "" && el.required) el.value = "";
      if (!el.checkValidity()) {
        ok = false;
        field.classList.add("invalid");
        el.setAttribute("aria-invalid", "true");
        var msg = document.createElement("span");
        msg.className = "error";
        msg.id = el.id + "-error";
        msg.textContent = el.validity.valueMissing ? messages.valueMissing : messages.typeMismatch;
        el.setAttribute("aria-describedby", msg.id);
        field.appendChild(msg);
      }
    });
    return ok;
  };

  $$("[data-ajax-form]").forEach(function (form) {
    var status = $(".form-status", form);
    var btn = $("button[type=submit]", form);
    var setStatus = function (kind, text) {
      status.hidden = false;
      status.className = "form-status " + kind;
      status.textContent = text;
    };
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (!validate(form)) {
        var first = $(".invalid input, .invalid textarea", form);
        if (first) first.focus();
        return;
      }
      if (!window.fetch) { form.submit(); return; }
      btn.disabled = true;
      fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "Accept": "application/json" }
      })
        .then(function (r) { return r.json().catch(function () { return { ok: false }; }); })
        .then(function (res) {
          if (res.ok) {
            form.reset();
            setStatus("ok", res.message || TX.sent);
            $$("[data-ts]", form).forEach(function (i) { i.value = String(Math.floor(Date.now() / 1000)); });
          } else {
            setStatus("err", res.message || TX.failed);
          }
        })
        .catch(function () {
          setStatus("err", TX.conn);
        })
        .then(function () { btn.disabled = false; });
    });
  });

  /* Bilderkarussell: alle 2 Sekunden das nächste Bild. Pause bei Maus/Fokus auf der Kachel, im Hintergrund-Tab und bei reduzierter Bewegung. */
  document.querySelectorAll("[data-karussell]").forEach(function (box) {
    var slides = box.querySelectorAll(".slide"), nr = 0, halt = false, tile = box.closest(".tile");
    if (slides.length < 2 || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    slides.forEach(function (s) { s.querySelector("img").loading = "eager"; });
    ["mouseenter", "focusin"].forEach(function (e) { tile.addEventListener(e, function (ev) { if (e !== "focusin" || ev.target.matches(":focus-visible")) halt = true; }); });
    ["mouseleave", "focusout"].forEach(function (e) { tile.addEventListener(e, function () { halt = false; }); });
    setInterval(function () {
      if (halt || document.hidden) return;
      for (var i = 1; i < slides.length; i++) {           /* nur fertig geladene Bilder zeigen */
        var n = (nr + i) % slides.length, b = slides[n].querySelector("img");
        if (b.complete && b.naturalWidth) {
          slides[nr].classList.remove("an");
          slides[n].classList.add("an");
          nr = n;
          return;
        }
      }
    }, 2000);
  });

  var params = new URLSearchParams(window.location.search);
  if (params.has("fehler")) {
    var st = $("[data-ajax-form] .form-status");
    if (st) {
      st.hidden = false;
      st.className = "form-status err";
      st.textContent = TX.errq;
    }
  }
})();
