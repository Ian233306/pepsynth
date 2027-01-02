/* pepsynth 证据库浏览页：展示 /api/evidence 的条目、证据边界、文献与核验状态，
   并可在条目上人工签署（POST /api/annotate，只向工作区 manual.yaml 追加）。 */
"use strict";

var SIGN_TARGETS = ["protecting_group", "chelation_metal", "literature"];
var SIGN_FIELDS = { protecting_group: "verified", chelation_metal: "verified", literature: "content_reviewed" };

var state = { sections: [], meta: null, depictionVersion: "" };

function $(id) { return document.getElementById(id); }

function el(tag, className, text) {
  var node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = text;
  return node;
}

function setStatus(text, kind) {
  var node = $("status");
  node.textContent = text || "";
  node.className = "status" + (kind ? " " + kind : "");
}

function fetchJson(url, options) {
  return fetch(url, options).then(function (resp) {
    return resp.json().then(function (data) {
      if (!resp.ok) throw new Error(data && data.error ? data.error : "HTTP " + resp.status);
      return data;
    });
  });
}

function postJson(url, payload) {
  return fetchJson(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

function itemText(item) {
  var parts = [item.id, item.name, item.note];
  (item.fields || []).forEach(function (f) { parts.push(f.label, f.value); });
  (item.evidence || []).forEach(function (e) { parts.push(e.type, e.ref, e.boundary, e.confidence); });
  (item.references || []).forEach(function (r) { parts.push(r); });
  (item.to_verify || []).forEach(function (t) { parts.push(t); });
  (item.manual || []).forEach(function (m) {
    parts.push(m.field, m.value, m.author, m.note, m.sequence);
  });
  return parts.join(" ").toLowerCase();
}

function isUnverified(item) {
  if (item.verified === false) return true;
  if (item.verified === true) return false;
  return (item.to_verify || []).length > 0;
}

function badgeOf(item) {
  if (item.verified === true) {
    var who = item.verified_by ? "（" + item.verified_by + (item.verified_on ? " " + item.verified_on : "") + "）" : "";
    return { cls: "ok", text: "已核验" + who };
  }
  if (item.verified === false) return { cls: "warn", text: "未核验" };
  return { cls: "", text: "未标注核验状态" };
}

function appendList(card, title, texts) {
  if (!texts.length) return;
  card.appendChild(el("div", "ev-sub", title + "（" + texts.length + "）"));
  var ul = el("ul", "ev-list");
  texts.forEach(function (t) { ul.appendChild(el("li", "", t)); });
  card.appendChild(ul);
}

function manualText(entry) {
  return [
    entry.field + " = " + entry.value,
    entry.author ? "签署人：" + entry.author : "",
    entry.date ? "日期：" + entry.date : "",
    entry.note ? "依据：" + entry.note : "",
    "限定序列：" + (entry.sequence || "*"),
  ].filter(Boolean).join(" · ");
}

function fieldRow(label, node) {
  var wrap = el("div", "field");
  wrap.appendChild(el("label", "", label));
  wrap.appendChild(node);
  return wrap;
}

function textInput(type, value) {
  var node = el("input");
  node.type = type;
  if (value !== undefined) node.value = value;
  return node;
}

function textArea(placeholder) {
  var node = el("textarea");
  node.rows = 2;
  node.placeholder = placeholder;
  return node;
}

function renderSignForm(item, section) {
  var target = section.sign_target;
  if (!target) return null;
  var isSign = SIGN_TARGETS.indexOf(target) >= 0;
  var isLit = target === "literature";
  var signField = SIGN_FIELDS[target] || (isSign ? "verified" : "");

  var box = el("details", "sign");
  box.appendChild(el("summary", "", "人工签署（追加到 manual.yaml）"));

  var field = textInput("text", isSign ? signField : "");
  field.readOnly = isSign;
  field.placeholder = isSign ? "签署类固定 " + signField : "字段名，如 实测值";
  var value = textArea(isSign ? (isLit ? "核对结论（要点/条件与原文一致等）" : "核实结论（脱除条件/正交性）") : "填写内容");
  var author = textInput("text");
  author.placeholder = isSign ? "必填：签署人" : "签署人（可空）";
  var date = textInput("date");
  var note = textArea(isSign ? (isLit ? "必填：依据/来源（原文页码/节或 DOI）" : "必填：依据/来源（DOI/PMID/CSD/厂商）") : "依据/来源（可空）");
  var sequence = textInput("text", "*");
  var status = el("div", "status");
  var button = el("button", "primary", "追加签署");
  button.type = "button";

  box.appendChild(fieldRow("字段 field", field));
  box.appendChild(fieldRow("内容 value", value));
  box.appendChild(fieldRow("签署人 author", author));
  box.appendChild(fieldRow("日期 date（留空取今天）", date));
  box.appendChild(fieldRow("依据 note", note));
  box.appendChild(fieldRow("限定序列 sequence（* = 所有序列）", sequence));
  var actions = el("div", "row");
  actions.appendChild(button);
  actions.appendChild(status);
  box.appendChild(actions);

  button.addEventListener("click", function () {
    var payload = {
      target: target,
      key: item.id || "",
      field: field.value,
      value: value.value,
      author: author.value,
      date: date.value,
      note: note.value,
      sequence: sequence.value,
    };
    button.disabled = true;
    status.className = "status";
    status.textContent = "正在追加…";
    postJson("/api/annotate", payload)
      .then(function () {
        return loadEvidence().then(function () {
          setStatus("已追加签署：" + payload.target + " / " + payload.key + " / " + payload.field, "ok");
        });
      })
      .catch(function (err) {
        status.className = "status error";
        status.textContent = "签署失败：" + err.message;
      })
      .finally(function () {
        button.disabled = false;
      });
  });
  return box;
}

function renderItem(item, section) {
  var card = el("div", "ev-item");
  var h3 = el("h3");
  h3.appendChild(el("span", "id", item.id || ""));
  h3.appendChild(document.createTextNode(item.name || item.id || ""));
  h3.appendChild(document.createTextNode(" "));
  var badge = badgeOf(item);
  h3.appendChild(el("span", "badge" + (badge.cls ? " " + badge.cls : ""), badge.text));
  card.appendChild(h3);

  var fields = item.fields || [];
  if (fields.length) {
    var box = el("div", "ev-fields");
    fields.forEach(function (f) {
      var line = el("div");
      line.appendChild(el("b", "", f.label + "："));
      line.appendChild(document.createTextNode(f.value));
      box.appendChild(line);
    });
    card.appendChild(box);
  }

  var evidence = (item.evidence || []).map(function (e) {
    return [
      e.type ? "[" + e.type + "]" : "",
      e.ref,
      e.boundary,
      e.confidence ? "置信度：" + e.confidence : "",
    ].filter(Boolean).join(" ");
  });
  appendList(card, "证据边界", evidence);
  appendList(card, "文献/来源", item.references || []);
  appendList(card, "待验证", item.to_verify || []);
  appendList(card, "人工签署", (item.manual || []).map(manualText));

  if (item.note) card.appendChild(el("div", "ev-sub", "核验备注：" + item.note));
  var form = renderSignForm(item, section || {});
  if (form) card.appendChild(form);
  return card;
}

function render() {
  var keyword = $("filter").value.trim().toLowerCase();
  var onlyUnverified = $("only-unverified").checked;
  var box = $("sections");
  box.replaceChildren();
  var total = 0;
  var shown = 0;

  state.sections.forEach(function (section) {
    var all = section.items || [];
    var items = all.filter(function (item) {
      if (onlyUnverified && !isUnverified(item)) return false;
      if (keyword && itemText(item).indexOf(keyword) < 0) return false;
      return true;
    });
    total += all.length;
    shown += items.length;
    if (!items.length) return;

    var details = el("details", "section");
    details.open = true;
    details.appendChild(el(
      "summary",
      "",
      section.title + " · " + (section.version || "无版本") + " · 显示 " + items.length + "/" + all.length + " 条"
    ));
    items.forEach(function (item) { details.appendChild(renderItem(item, section)); });
    box.appendChild(details);
  });

  if (!box.childNodes.length) box.appendChild(el("p", "muted", "没有匹配的条目。"));
  setStatus("共 " + total + " 条，显示 " + shown + " 条", "ok");
}

function renderMeta() {
  var meta = state.meta || {};
  var parts = [
    "工具版本：" + (meta.version || "未知"),
    "规则库：" + (meta.rules_version || "未提供"),
    "工作区：" + (meta.workspace || ""),
  ];
  if (state.depictionVersion) parts.push("结构模板：" + state.depictionVersion);
  $("meta").textContent = parts.join(" · ");
}

function loadMeta() {
  return fetchJson("/api/meta").then(function (meta) {
    state.meta = meta;
    renderMeta();
    return meta;
  });
}

function loadEvidence() {
  return fetchJson("/api/evidence").then(function (data) {
    state.sections = data.sections || [];
    state.depictionVersion = data.depiction_version || "";
    renderMeta();
    render();
  });
}

$("filter").addEventListener("input", render);
$("only-unverified").addEventListener("change", render);

loadMeta()
  .then(loadEvidence)
  .catch(function (err) {
    $("sections").replaceChildren();
    setStatus("加载失败：" + err.message, "error");
  });
