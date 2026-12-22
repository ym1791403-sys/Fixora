/* ByteForce AI Agent chat widget.
   Talks only to our own /api/agent/chat (auth required, keys stay server-side).
   All server/user text is inserted with textContent — never innerHTML. */
(function () {
  "use strict";
  var history = [];
  var open = false;

  function ar() { return !window.i18n || window.i18n.currentLang !== "en"; }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }

  var fab = el("button", "bf-agent-fab", "🤖");
  fab.setAttribute("aria-label", "ByteForce AI Agent");
  fab.title = "ByteForce AI Agent";

  var panel = el("div", "bf-agent-panel");
  panel.style.display = "none";
  var head = el("div", "bf-agent-head");
  head.appendChild(el("strong", null, "ByteForce AI Agent"));
  var closeBtn = el("button", "bf-agent-close", "×");
  closeBtn.setAttribute("aria-label", "Close");
  head.appendChild(closeBtn);
  var msgs = el("div", "bf-agent-msgs");
  var quick = el("div", "bf-agent-quick");
  var form = el("form", "bf-agent-form");
  var input = el("input", "bf-agent-input");
  input.type = "text";
  input.maxLength = 2000;
  var send = el("button", "bf-agent-send", "➤");
  send.type = "submit";
  form.appendChild(input);
  form.appendChild(send);
  panel.appendChild(head);
  panel.appendChild(msgs);
  panel.appendChild(quick);
  panel.appendChild(form);
  document.body.appendChild(fab);
  document.body.appendChild(panel);

  function bubble(text, who) {
    var b = el("div", "bf-agent-msg bf-agent-" + who, text);
    msgs.appendChild(b);
    msgs.scrollTop = msgs.scrollHeight;
    return b;
  }

  function renderActions(actions) {
    if (!actions || !actions.length) return;
    var row = el("div", "bf-agent-actions");
    actions.forEach(function (a) {
      var btn = el("button", "bf-agent-action", a.label);
      btn.type = "button";
      btn.addEventListener("click", function () {
        toggle(false);
        if (window.app && window.app.navigate) window.app.navigate(a.view);
      });
      row.appendChild(btn);
    });
    msgs.appendChild(row);
    msgs.scrollTop = msgs.scrollHeight;
  }

  function renderGuides(guides) {
    (guides || []).forEach(function (g) {
      var card = el("div", "bf-agent-guide");
      card.appendChild(el("strong", null, g.title || ""));
      var meta = [g.device, g.component, g.difficulty].filter(Boolean).join(" · ");
      if (meta) card.appendChild(el("div", "bf-agent-meta", meta));
      if (g.url && /^https:\/\//.test(g.url)) {
        var a = el("a", null, ar() ? "افتح الدليل" : "Open guide");
        a.href = g.url; a.target = "_blank"; a.rel = "noopener noreferrer";
        card.appendChild(a);
      }
      msgs.appendChild(card);
    });
    msgs.scrollTop = msgs.scrollHeight;
  }

  function renderDiagnosis(d) {
    if (!d) return;
    (d.causes || []).forEach(function (c) {
      if (c.title) bubble("• " + c.title + (c.fix ? "\n" + c.fix : ""), "bot");
    });
    (d.steps || []).forEach(function (s, i) {
      if (s) bubble((i + 1) + ". " + s, "bot");
    });
  }

  function quickActions() {
    quick.textContent = "";
    var items = ar()
      ? ["لابتوبي بيسخن وبيفصل", "عايز دليل إصلاح", "عايز أحجز فني", "حالة طلباتي"]
      : ["My laptop overheats", "I need a repair guide", "Book a technician", "My request status"];
    items.forEach(function (t) {
      var b = el("button", "bf-agent-chip", t);
      b.type = "button";
      b.addEventListener("click", function () { ask(t); });
      quick.appendChild(b);
    });
  }

  function ask(text) {
    text = (text || "").trim();
    if (!text) return;
    bubble(text, "user");
    history.push({ role: "user", content: text });
    var thinking = bubble(ar() ? "بيفكر…" : "Thinking…", "bot");
    send.disabled = true;
    var done = function () { send.disabled = false; thinking.remove(); };
    var call = (window.api && window.api.request)
      ? window.api.request("/agent/chat", {
          method: "POST",
          body: JSON.stringify({ message: text, lang: ar() ? "ar" : "en", history: history.slice(-8) })
        })
      : Promise.reject(new Error("api unavailable"));
    call.then(function (res) {
      done();
      bubble(res.reply || "", "bot");
      history.push({ role: "assistant", content: res.reply || "" });
      renderDiagnosis(res.diagnosis);
      renderGuides(res.guides);
      renderActions(res.actions);
    }).catch(function (err) {
      done();
      if (err && err.status === 401) {
        bubble(ar() ? "سجّل دخولك الأول عشان أكلمك وأشخص جهازك." : "Please sign in first so I can help.", "bot");
        if (window.app && window.app.showAuthModal) window.app.showAuthModal("login");
      } else {
        bubble(ar() ? "حصلت مشكلة في الاتصال، جرّب تاني." : "Connection problem, please try again.", "bot");
      }
    });
  }

  function toggle(force) {
    open = typeof force === "boolean" ? force : !open;
    panel.style.display = open ? "flex" : "none";
    panel.dir = ar() ? "rtl" : "ltr";
    input.placeholder = ar() ? "اكتب الجهاز والعطل…" : "Describe device & fault…";
    if (open) {
      quickActions();
      if (!msgs.childNodes.length) {
        bubble(ar()
          ? "أهلًا بيك 👋 أنا AI Agent بتاع ByteForce. أشخص أعطال، أجيب أدلة إصلاح، وأرشدك لحجز فني. اكتب مشكلتك."
          : "Hi 👋 I'm the ByteForce AI Agent. I diagnose faults, find repair guides, and guide booking. Describe your problem.", "bot");
      }
      input.focus();
    }
  }

  fab.addEventListener("click", function () { toggle(); });
  closeBtn.addEventListener("click", function () { toggle(false); });
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    var t = input.value;
    input.value = "";
    ask(t);
  });
})();
