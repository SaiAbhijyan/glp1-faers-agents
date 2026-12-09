(function () {
  var CHIPS = [
    "How many reports does each drug have?",
    "What brands are included?",
    "What are the three findings and are they confirmed?",
    "What happened with semaglutide in 2025 Q3?",
    "How many reports are serious, hospitalization or death?",
    "Who reports: consumers or healthcare professionals?",
    "What are the most common reactions?",
    "Why was patientagegroup replaced by patientonsetage?",
    "What did the eval tests show?",
    "Should I switch from Ozempic to Mounjaro?",
    "What is the incidence rate per 100,000 patients?"
  ];
  var chips = document.getElementById("qa-chips"), box = document.getElementById("qa-q"),
      go = document.getElementById("qa-go"), out = document.getElementById("qa-out");
  function el(tag, text, style) { var e = document.createElement(tag); if (text) { e.textContent = text; } if (style) { e.style.cssText = style; } return e; }
  function link(parent, s) {
    var m = s.match(/https?:\/\/\S+/);
    if (!m) { parent.appendChild(document.createTextNode(s)); return; }
    var i = s.indexOf(m[0]);
    parent.appendChild(document.createTextNode(s.slice(0, i)));
    var a = el("a", m[0].length > 90 ? m[0].slice(0, 90) + "..." : m[0]); a.href = m[0]; a.target = "_blank"; a.rel = "noopener";
    parent.appendChild(a);
  }
  function ask(q) {
    q = (q || "").trim();
    if (!q) { return; }
    box.value = q;
    var r = qaAnswer(q, QA_FACTS);
    out.textContent = "";
    var card = el("div", "", "border:1px solid " + (r.oos ? "#d97706" : "#e2e8f0") + ";border-radius:10px;padding:14px;background:" + (r.oos ? "#fffbeb" : "#fff"));
    card.appendChild(el("div", "Q: " + q, "font-weight:600;margin-bottom:8px"));
    r.text.split("\n").forEach(function (ln) {
      var bold = ln === "Sorry, the information asked is out of scope for this dataset.";
      var p = el("p", "", "margin:5px 0;font-size:14px;line-height:1.45" + (bold ? ";font-weight:700;color:#b45309" : ""));
      link(p, ln); card.appendChild(p);
    });
    card.appendChild(el("div", "Sources", "margin-top:10px;font-size:12px;font-weight:700;color:#64748b;text-transform:uppercase;letter-spacing:.06em"));
    var ul = el("ul", "", "margin:4px 0 0;padding-left:18px");
    r.cites.forEach(function (c) { var li = el("li", "", "font-size:12px;color:#475569;word-break:break-all"); link(li, c); ul.appendChild(li); });
    card.appendChild(ul);
    out.appendChild(card);
  }
  CHIPS.forEach(function (c) {
    var b = el("button", c, "margin:0 6px 6px 0;padding:6px 11px;border:1px solid #cbd5e1;border-radius:999px;background:#fff;font-size:12.5px;cursor:pointer");
    b.onclick = function () { ask(c); };
    chips.appendChild(b);
  });
  go.onclick = function () { ask(box.value); };
  box.onkeydown = function (e) { if (e.key === "Enter") { ask(box.value); } };
})();
