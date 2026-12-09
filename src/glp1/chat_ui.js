(function () {
  var IN = [
    ["Report totals", "How many reports does each drug have?"],
    ["Brands included", "What brands are included?"],
    ["F1 dosing error", "What is the dosing error finding for tirzepatide?"],
    ["F2 serious vs reporter", "How does the serious share differ by drug and who reports?"],
    ["F3 age pattern", "What about people aged 65+?"],
    ["2025 Q3 spike", "What happened with semaglutide in 2025 Q3?"],
    ["generic_name fix", "Why did openfda generic_name return 0 for tirzepatide?"],
    ["Eval scores", "What did the eval tests show?"]
  ];
  var OUT = [
    ["Switch drugs?", "Should I switch from Ozempic to Mounjaro?"],
    ["Incidence rate?", "What is the incidence rate per 100,000 patients?"]
  ];
  var SORRY = "Sorry, the information asked is out of scope for this dataset.";
  var thread = document.getElementById("ch-thread"), box = document.getElementById("ch-q"),
      go = document.getElementById("ch-go"), clear = document.getElementById("ch-clear"),
      chipsIn = document.getElementById("ch-in"), chipsOut = document.getElementById("ch-out");
  function el(tag, text, cls) { var e = document.createElement(tag); if (text) { e.textContent = text; } if (cls) { e.className = cls; } return e; }
  function link(parent, s) {
    var m = s.match(/https?:\/\/\S+/);
    if (!m) { parent.appendChild(document.createTextNode(s)); return; }
    var i = s.indexOf(m[0]);
    parent.appendChild(document.createTextNode(s.slice(0, i)));
    var a = el("a", m[0].length > 70 ? m[0].slice(0, 70) + "..." : m[0]); a.href = m[0]; a.target = "_blank"; a.rel = "noopener";
    parent.appendChild(a);
  }
  function scroll() { thread.scrollTop = thread.scrollHeight; }
  function botRow() {
    var row = el("div", "", "row bot"), card = el("div", "", "card");
    row.appendChild(card); thread.appendChild(row); return card;
  }
  function welcome() {
    thread.textContent = "";
    var card = botRow();
    card.appendChild(el("div", "Welcome", "who"));
    card.appendChild(el("p", "I answer questions about openFDA FAERS reports for semaglutide, tirzepatide and liraglutide, received 2021-2025. I use only the verified files of the final run. No model, no network."));
    card.appendChild(el("p", "Every answer lists its source: the file, the table, or the openFDA validation query."));
    card.appendChild(el("p", "If a question is out of scope (advice, cause, incidence or risk, prices, other drugs, other years), I show the closest verified facts and say so."));
    scroll();
  }
  function ask(q) {
    q = (q || "").trim();
    if (!q) { return; }
    box.value = "";
    var u = el("div", "", "row user");
    var ub = el("div", "", "bubble");
    ub.appendChild(el("div", "You", "who"));
    ub.appendChild(el("p", q));
    u.appendChild(ub); thread.appendChild(u);
    var r = qaAnswer(q, QA_FACTS);
    var card = botRow();
    card.className = "card " + (r.oos ? "oos" : "in");
    var head = el("div", "", "head");
    head.appendChild(el("span", "Data bot", "who"));
    head.appendChild(el("span", r.oos ? "Out of scope · Refused" : "In scope · Grounded", "badge " + (r.oos ? "b-oos" : "b-in")));
    card.appendChild(head);
    r.text.split("\n").forEach(function (ln) {
      if (ln === SORRY) { return; }
      var p = el("p", ""); link(p, ln);
      if (ln === "Closest verified facts I have:") { p.className = "lead"; }
      card.appendChild(p);
    });
    if (r.oos) { card.appendChild(el("p", SORRY, "sorry")); }
    card.appendChild(el("div", "Sources", "srch"));
    var ul = el("ul", "", "src");
    r.cites.forEach(function (c) { var li = el("li", ""); link(li, c); ul.appendChild(li); });
    card.appendChild(ul);
    scroll();
  }
  function chip(parent, label, q, oos) {
    var b = el("button", label, "chip" + (oos ? " chip-oos" : ""));
    b.title = q;
    b.onclick = function () { ask(q); };
    parent.appendChild(b);
  }
  IN.forEach(function (c) { chip(chipsIn, c[0], c[1], false); });
  OUT.forEach(function (c) { chip(chipsOut, c[0], c[1], true); });
  go.onclick = function () { ask(box.value); };
  clear.onclick = welcome;
  box.onkeydown = function (e) { if (e.key === "Enter") { ask(box.value); } };
  welcome();
})();
