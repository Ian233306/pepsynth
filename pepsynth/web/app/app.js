/* pepsynth 桌面主页：只读报告列表 + Markdown 渲染。无外部依赖、无 CDN。 */
"use strict";

var state = { reports: [] };

function $(id) { return document.getElementById(id); }

function setStatus(text, kind) {
  var el = $("status");
  el.textContent = text || "";
  el.className = "status" + (kind ? " " + kind : "");
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}

function rewriteAssetUrl(src, ctx) {
  var s = src.trim();
  if (!/^(assets\/|\.\/assets\/)/i.test(s)) return "";
  var rel = s.replace(/^\.\//, "").replace(/^assets\//i, "assets/");
  var segs = rel.split("/").map(encodeURIComponent);
  return "/api/reports/" + encodeURIComponent(ctx.slug) + "/versions/" + ctx.version + "/assets/" + segs.join("/");
}

function inlineMd(s, ctx) {
  var out = escapeHtml(s);
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, function (m, alt, src) {
    var url = rewriteAssetUrl(src, ctx);
    return url ? '<img alt="' + alt + '" src="' + url + '">' : '<span class="muted">[图片省略：' + alt + ']</span>';
  });
  out = out.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, function (m, text, href) {
    if (/^https?:/i.test(href) || href.charAt(0) === "#") return '<a href="' + escapeHtml(href) + '" target="_blank" rel="noreferrer">' + text + "</a>";
    return text;
  });
  return out;
}

function stripFrontmatter(lines) {
  if (!lines.length || !/^---\s*$/.test(lines[0])) return lines;
  var end = -1;
  for (var j = 1; j < Math.min(lines.length, 60); j++) {
    if (/^---\s*$/.test(lines[j])) { end = j; break; }
  }
  if (end < 0) return lines;
  for (var k = 1; k < end; k++) {
    if (/^[A-Za-z_][\w.-]*\s*:/.test(lines[k])) return lines.slice(end + 1);
  }
  return lines;
}

function renderMarkdown(md, ctx) {
  var lines = stripFrontmatter(String(md).replace(/\r\n/g, "\n").split("\n"));
  var html = [];
  var i = 0;
  function isTableDivider(line) { return /^\s*\|?\s*:?-{2,}[:\s|]*$/.test(line) && line.indexOf("|") >= 0 || /^\s*\|(\s*:?-+:?\s*\|)+\s*$/.test(line); }
  function splitRow(line) {
    return line.replace(/^\s*\|/, "").replace(/\|\s*$/, "").split("|").map(function (c) { return c.trim(); });
  }
  while (i < lines.length) {
    var line = lines[i];
    if (/^\s*```/.test(line)) {
      var buf = [];
      i += 1;
      while (i < lines.length && !/^\s*```/.test(lines[i])) { buf.push(lines[i]); i += 1; }
      i += 1;
      html.push("<pre><code>" + escapeHtml(buf.join("\n")) + "</code></pre>");
      continue;
    }
    var hm = line.match(/^(#{1,6})\s+(.*)$/);
    if (hm) { html.push("<h" + hm[1].length + ">" + inlineMd(hm[2], ctx) + "</h" + hm[1].length + ">"); i += 1; continue; }
    if (/^\s*(---+|\*\*\*+)\s*$/.test(line) && line.indexOf("|") < 0) { html.push("<hr>"); i += 1; continue; }
    if (/^\s*\|.*\|?\s*$/.test(line) && i + 1 < lines.length && isTableDivider(lines[i + 1])) {
      var head = splitRow(line);
      i += 2;
      var rows = [];
      while (i < lines.length && /^\s*\|.*\|?\s*$/.test(lines[i])) { rows.push(splitRow(lines[i])); i += 1; }
      var t = ["<table><thead><tr>"];
      head.forEach(function (c) { t.push("<th>" + inlineMd(c, ctx) + "</th>"); });
      t.push("</tr></thead><tbody>");
      rows.forEach(function (r) {
        t.push("<tr>");
        head.forEach(function (_, idx) { t.push("<td>" + inlineMd(r[idx] || "", ctx) + "</td>"); });
        t.push("</tr>");
      });
      t.push("</tbody></table>");
      html.push(t.join(""));
      continue;
    }
    var listM = line.match(/^\s*([-*]|\d+\.)\s+/);
    if (listM) {
      var ordered = /\d/.test(listM[1]);
      var items = [];
      while (i < lines.length) {
        var m2 = lines[i].match(/^\s*([-*]|\d+\.)\s+(.*)$/);
        if (!m2 || /\d/.test(m2[1]) !== ordered) break;
        items.push("<li>" + inlineMd(m2[2], ctx) + "</li>");
        i += 1;
      }
      html.push(ordered ? "<ol>" + items.join("") + "</ol>" : "<ul>" + items.join("") + "</ul>");
      continue;
    }
    if (/^\s*>/.test(line)) {
      var quote = [];
      while (i < lines.length && /^\s*>/.test(lines[i])) {
        quote.push(lines[i].replace(/^\s*>\s?/, ""));
        i += 1;
      }
      html.push("<blockquote>" + quote.map(function (q) { return inlineMd(q, ctx); }).join("<br>") + "</blockquote>");
      continue;
    }
    if (!line.trim()) { i += 1; continue; }
    var para = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,6}\s|\s*```|\s*\||\s*([-*]|\d+\.)\s|\s*>)/.test(lines[i])) {
      para.push(inlineMd(lines[i], ctx));
      i += 1;
    }
    html.push("<p>" + para.join("<br>") + "</p>");
  }
  return html.join("\n");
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
    var parts = [];
    parts.push("工具版本：" + escapeHtml(meta.version));
    parts.push("规则库：" + escapeHtml(meta.rules_version || "未提供"));
    parts.push("工作区：<code>" + escapeHtml(meta.workspace || "") + "</code>");
    $("meta").innerHTML = parts.join(" · ");
    return meta;
  });
}

function loadReports() {
  return fetchJson("/api/reports").then(function (data) {
    state.reports = data.reports || [];
    renderReportList();
  });
}

function renderReportList() {
  var box = $("reports");
  if (!state.reports.length) {
    box.innerHTML = '<p class="muted">工作区暂无报告。用 CLI 生成：<code>python -m pepsynth analyze "序列" --out &lt;工作区&gt;</code></p>';
    return;
  }
  box.innerHTML = "";
  state.reports.forEach(function (r) {
    var item = document.createElement("div");
    item.className = "report-item";
    var opts = r.versions.map(function (v) {
      var label = "v" + v.version + " · " + (v.generated_at || "");
      return '<option value="' + v.version + '"' + (v.version === r.latest ? " selected" : "") + ">" + escapeHtml(label) + "</option>";
    }).join("");
    item.innerHTML =
      '<div class="slug">' + escapeHtml(r.slug) + '</div>' +
      '<div class="seq">' + escapeHtml(r.sequence || "") + '</div>' +
      '<div class="row"><select>' + opts + '</select><button type="button">查看</button></div>';
    var select = item.querySelector("select");
    item.querySelector("button").addEventListener("click", function () {
      showReport(r.slug, parseInt(select.value, 10));
    });
    box.appendChild(item);
    if (!requestSeq) {
      showReport(r.slug, r.latest);
    }
  });
}

var requestSeq = 0;

function showReport(slug, version) {
  var seq = ++requestSeq;
  var ctx = { slug: slug, version: version };
  setStatus("正在加载 " + slug + " v" + version + " …");
  fetch("/api/reports/" + encodeURIComponent(slug) + "/versions/" + version + "?format=md")
    .then(function (resp) {
      return resp.text().then(function (text) {
        if (!resp.ok) {
          var msg = text;
          try { msg = JSON.parse(text).error || text; } catch (e) { /* 原文 */ }
          throw new Error(msg);
        }
        return text;
      });
    })
    .then(function (md) {
      if (seq !== requestSeq) return;
      $("content").innerHTML = renderMarkdown(md, ctx);
      $("content").scrollTop = 0;
      setStatus("已加载 " + slug + " v" + version + "（只读快照）", "ok");
    })
    .catch(function (err) {
      if (seq !== requestSeq) return;
      $("content").innerHTML = '<p class="muted">未加载报告。</p>';
      setStatus("加载失败：" + err.message, "error");
    });
}

$("btn-open-workspace").addEventListener("click", function () {
  setStatus("正在打开工作区文件夹…");
  fetchJson("/api/open-workspace", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" })
    .then(function () { setStatus("已在资源管理器中打开工作区。", "ok"); })
    .catch(function (err) { setStatus("打开失败：" + err.message, "error"); });
});

loadMeta().then(loadReports).catch(function (err) {
  $("reports").innerHTML = "";
  setStatus("初始化失败：" + err.message, "error");
});
