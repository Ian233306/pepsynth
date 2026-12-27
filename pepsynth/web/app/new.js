/* pepsynth 新建分析页：选项清单来自 /api/options，提交走 POST /api/generate-report。 */
"use strict";

var PAIR_KEY = {
  sidechain: "lactams",
  disulfide: "disulfides",
  staple: "staples",
  "diaryl-ether": "diaryl_ethers",
  triazole: "triazoles",
  thioether: "thioethers",
};

var PAIR_PLACEHOLDER = {
  sidechain: "内酰胺配对，如 1-5 或 N-2、1-C",
  disulfide: "二硫配对（Cys 位置），如 1-3 或 1-3, 2-5",
  staple: "订书肽配对（S5/R8 位置），如 4-8",
  "diaryl-ether": "二芳基醚配对（3-I-Tyr 与 Tyr），如 2-9",
  triazole: "三唑配对，如 N-2 或 3-5",
  thioether: "硫醚配对，如 2-5 或 N-6",
};

function $(id) { return document.getElementById(id); }

function setStatus(text, kind) {
  var el = $("status");
  el.textContent = text || "";
  el.className = "status" + (kind ? " " + kind : "");
}

function showError(message) {
  var box = $("error");
  box.textContent = message || "";
  box.hidden = !message;
}

function splitList(raw) {
  return String(raw || "").split(/[,\s，、;；]+/).filter(Boolean);
}

function fillSelect(select, items, blankLabel) {
  select.replaceChildren();
  if (blankLabel) {
    var blank = document.createElement("option");
    blank.value = "";
    blank.textContent = blankLabel;
    select.appendChild(blank);
  }
  items.forEach(function (item) {
    var opt = document.createElement("option");
    opt.value = item.key;
    opt.textContent = item.label || item.name || item.key;
    select.appendChild(opt);
  });
}

function fillDatalist(id, keys) {
  var list = $(id);
  list.replaceChildren();
  keys.forEach(function (key) {
    var opt = document.createElement("option");
    opt.value = key;
    list.appendChild(opt);
  });
}

function fetchJson(url, options) {
  return fetch(url, options).then(function (resp) {
    return resp.json().then(function (data) {
      if (!resp.ok) throw new Error(data && data.error ? data.error : "HTTP " + resp.status);
      return data;
    });
  });
}

function loadMeta() {
  return fetchJson("/api/meta").then(function (meta) {
    var parts = [
      "工具版本：" + meta.version,
      "规则库：" + (meta.rules_version || "未提供"),
      "工作区：" + meta.workspace,
    ];
    $("meta").textContent = parts.join(" · ");
    return meta;
  });
}

function loadOptions() {
  return fetchJson("/api/options").then(function (data) {
    fillSelect($("cyc"), data.cyclization || []);
    fillSelect($("protected"), data.protected_forms || []);
    fillSelect($("resin"), (data.resins || []).map(function (r) {
      return { key: r.key, label: r.name + (r.cleavage ? "（" + r.cleavage + "）" : "") };
    }), "无（不画树脂结合态）");
    fillDatalist("dl-labels", (data.labels || []).map(function (l) { return l.key; }));
    fillDatalist("dl-metals", (data.chelation_metals || []).map(function (m) { return m.key; }));
    fillDatalist("dl-salts", (data.salts || []).map(function (s) { return s.key; }));
    fillDatalist("dl-counterions", (data.counterions || []).map(function (c) { return c.key; }));

    var families = (data.label_families || []).concat(data.branched_label_families || []);
    var familyText = families.map(function (f) {
      return f.name + "（n=" + f.n_min + "–" + f.n_max + "）";
    }).join("、");
    var aliases = (data.non_natural || []).map(function (a) { return a.alias; });
    var hint = "可用非天然残基别名（" + aliases.length + " 个）：" + aliases.slice(0, 24).join("、") +
      (aliases.length > 24 ? " …" : "");
    if (familyText) hint += "；PEG 类标记：" + familyText;
    $("alias-hint").textContent = hint;

    var groups = (data.protecting_groups || []).map(function (g) { return g.key; });
    $("protections").placeholder = "如 K=" + (groups[0] || "Mtt");
    return data;
  });
}

function syncCyclization() {
  var cyc = $("cyc").value;
  var pairs = $("pairs");
  var needed = !!PAIR_KEY[cyc];
  pairs.disabled = !needed;
  pairs.placeholder = needed ? PAIR_PLACEHOLDER[cyc] : "该环化方式不需要配对位点";
  $("pairs-hint").textContent = needed
    ? "必填：" + PAIR_PLACEHOLDER[cyc]
    : "选择需要配对的环化方式后填写。";
}

function numberOf(id, label) {
  var raw = $(id).value.trim();
  if (raw === "") return null;
  var value = Number(raw);
  if (!isFinite(value)) throw new Error(label + " 不是合法数值：" + raw);
  return value;
}

function collectOptions() {
  var options = {};
  var cyc = $("cyc").value || "none";
  options.cyclization = cyc;

  if (PAIR_KEY[cyc]) {
    var pairs = splitList($("pairs").value);
    if (!pairs.length) throw new Error("该环化方式需要至少一个配对位点（如 1-3）。");
    options[PAIR_KEY[cyc]] = pairs;
  }

  var labels = splitList($("labels").value);
  if ((cyc === "triazole" || cyc === "thioether") && !labels.length) {
    throw new Error("三唑/硫醚环化需要反应标记（如 Azide@N, Alkyne@K1；硫醚用 Maleimide@位置）。");
  }
  if (labels.length) options.labels = labels;

  var protectedForm = $("protected").value;
  if (protectedForm && protectedForm !== "none") options.protected = protectedForm;

  var protections = splitList($("protections").value);
  if (protections.length) options.protections = protections;

  var metals = splitList($("metals").value);
  if (metals.length) options.metals = metals;

  var salts = splitList($("salts").value);
  if (salts.length) options.salts = salts;

  var counterions = splitList($("counterions").value);
  if (counterions.length) options.counterions = counterions;

  var protonations = splitList($("protonations").value);
  if (protonations.length) options.protonations = protonations;

  var resin = $("resin").value;
  if (resin) options.resin = resin;

  var axial = $("axial-water").value.trim();
  if (axial !== "") {
    var axialValue = Number(axial);
    if (!Number.isInteger(axialValue) || axialValue < 0 || axialValue > 4) {
      throw new Error("轴向水必须是 0–4 的整数。");
    }
    options.axial_water = axialValue;
  }

  var ph = numberOf("ph", "pH");
  if (ph !== null) options.ph = ph;

  var scaleKeys = [
    ["target-mass", "target_mass_mg", "目标产量"],
    ["resin-loading", "resin_loading_mmol_g", "树脂载量"],
    ["excess", "excess_equiv", "过量倍数"],
  ];
  scaleKeys.forEach(function (item) {
    var value = numberOf(item[0], item[2]);
    if (value !== null) options[item[1]] = value;
  });

  var name = $("name").value.trim();
  if (name) options.name = name;
  return options;
}

function addKv(box, label, value) {
  var line = document.createElement("div");
  var strong = document.createElement("b");
  strong.textContent = label + "：";
  line.appendChild(strong);
  line.appendChild(document.createTextNode(value));
  box.appendChild(line);
}

function renderResult(data) {
  var out = $("result");
  out.hidden = false;
  $("svg").replaceChildren();
  if (data.structure_svg) {
    var raw = String(data.structure_svg);
    var idx = raw.indexOf("<svg");
    $("svg").innerHTML = idx >= 0 ? raw.slice(idx) : raw; // 服务端 RDKit 本地生成，无脚本
  } else {
    $("svg").textContent = "（未渲染）";
  }

  var kv = $("kv");
  kv.replaceChildren();
  addKv(kv, "报告版本", data.slug + " v" + data.version + "（已写入工作区，主页报告列表可见）");
  addKv(kv, "结构形式", data.structure_status === "已渲染" ? data.structure_form : "未渲染");
  addKv(kv, "规范化序列", data.proforma || "");
  addKv(kv, "残基数", String(data.length));
  if (data.mono_mass !== null && data.mono_mass !== undefined) {
    addKv(kv, "单同位素质量", Number(data.mono_mass).toFixed(4) + " Da");
  }
  if (data.avg_mass !== null && data.avg_mass !== undefined) {
    addKv(kv, "平均质量", Number(data.avg_mass).toFixed(4) + " Da");
  }
  if (data.formula) addKv(kv, "分子式", data.formula);
  addKv(kv, "证据概况", "风险项 " + data.risk_count + " 项；待验证 " + data.to_verify_count + " 项");

  var notes = $("notes");
  notes.replaceChildren();
  if (data.structure_reason) {
    var warn = document.createElement("div");
    warn.className = "warn-item";
    warn.textContent = "结构式未渲染：" + data.structure_reason;
    notes.appendChild(warn);
  }
  if (data.report_url) {
    var link = document.createElement("a");
    link.href = data.report_url;
    link.textContent = "查看该版本报告 Markdown";
    var wrap = document.createElement("div");
    wrap.className = "hint";
    wrap.appendChild(link);
    notes.appendChild(wrap);
  }
}

function submit() {
  showError("");
  var sequence = $("seq").value.trim();
  if (!sequence) {
    $("result").hidden = true;
    setStatus("未提交", "error");
    showError("请输入 ProForma 序列。");
    return;
  }
  var options;
  try {
    options = collectOptions();
  } catch (err) {
    $("result").hidden = true;
    setStatus("未提交", "error");
    showError(err.message);
    return;
  }
  $("submit").disabled = true;
  setStatus("正在生成报告（结构式与证据一并落盘）…", "");
  fetchJson("/api/generate-report", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sequence: sequence, options: options }),
  })
    .then(function (data) {
      renderResult(data);
      setStatus("报告已生成：" + data.slug + " v" + data.version, "ok");
    })
    .catch(function (err) {
      $("result").hidden = true;
      showError("生成失败：" + err.message);
      setStatus("生成失败", "error");
    })
    .finally(function () {
      $("submit").disabled = false;
    });
}

$("cyc").addEventListener("change", syncCyclization);
$("submit").addEventListener("click", submit);

loadMeta()
  .then(loadOptions)
  .then(function () {
    syncCyclization();
    setStatus("选项清单已载入（规则库版本见页首）。", "ok");
  })
  .catch(function (err) {
    showError("初始化失败：" + err.message);
    setStatus("初始化失败", "error");
  });
