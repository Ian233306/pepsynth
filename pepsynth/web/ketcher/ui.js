/* pepsynth Ketcher 绘图页控制器：画布 → /api/convert → ProForma 片段；/api/check → 理化量 */
(function () {
  'use strict';

  const EXAMPLES = [
    { mode: 'residue', label: 'Aib（α-氨基异丁酸）', base: '', smiles: 'CC(C)(N)C(=O)O' },
    { mode: 'residue', label: 'β-Ala（β-丙氨酸）', base: '', smiles: 'NCCC(=O)O' },
    { mode: 'residue', label: 'Sar（肌氨酸）', base: '', smiles: 'CNCC(=O)O' },
    { mode: 'residue', label: 'Nle（L-正亮氨酸）', base: '', smiles: 'CCCC[C@@H](N)C(=O)O' },
    { mode: 'modification', label: '磷酸化 Ser（+HO3P）', base: 'S', smiles: 'N[C@@H](COP(=O)(O)O)C(=O)O' },
    { mode: 'modification', label: '乙酰化 Lys（+C2H2O）', base: 'K', smiles: 'N[C@@H](CCCCNC(C)=O)C(=O)O' },
    { mode: 'modification', label: 'N-甲基 Gly（+CH2）', base: 'G', smiles: 'CNCC(=O)O' },
    { mode: 'modification', label: 'Met 亚砜（+O）', base: 'M', smiles: 'CS(=O)CC[C@@H](N)C(=O)O' },
  ];

  const state = { ready: false, busy: false, peptideCanvas: false, lastAutoCheck: '', lastToken: '' };

  function $(id) { return document.getElementById(id); }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function errMsg(err) {
    if (!err) return '未知错误';
    return err.message ? err.message : String(err);
  }

  function currentKind() {
    const checked = document.querySelector('input[name="kind"]:checked');
    return checked ? checked.value : 'residue';
  }

  function setStatus(node, text, cls) {
    node.textContent = text;
    node.className = 'status' + (cls ? ' ' + cls : '');
  }

  function setKind(kind) {
    document.querySelectorAll('input[name="kind"]').forEach((r) => { r.checked = (r.value === kind); });
    $('base-field').hidden = (kind !== 'modification');
    renderExamples();
  }

  function renderExamples() {
    const box = $('examples');
    const kind = currentKind();
    box.replaceChildren();
    EXAMPLES.filter((ex) => ex.mode === kind).forEach((ex) => {
      const btn = el('button', 'chip', ex.label);
      btn.type = 'button';
      btn.addEventListener('click', () => loadExample(ex));
      box.appendChild(btn);
    });
  }

  function hideResult() {
    $('result').hidden = true;
    $('result-error').hidden = true;
  }

  function fillBaseOptions(list) {
    const select = $('base-aa');
    select.replaceChildren();
    list.forEach((aa) => {
      const opt = document.createElement('option');
      opt.value = aa.code;
      opt.textContent = `${aa.code} — ${aa.three}（${aa.cn}）`;
      select.appendChild(opt);
    });
    select.value = 'S';
  }

  function fillGenOptions() {
    fetch('/api/options')
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!data || !data.ok) return;
        const select = $('gen-protected');
        select.replaceChildren();
        (data.protected_forms || []).forEach((form) => {
          const opt = document.createElement('option');
          opt.value = form.key;
          opt.textContent = form.name || form.key;
          select.appendChild(opt);
        });
        const fill = (id, keys) => {
          const list = $(id);
          list.replaceChildren();
          keys.forEach((key) => {
            const opt = document.createElement('option');
            opt.value = key;
            list.appendChild(opt);
          });
        };
        fill('gen-dl-salts', (data.salts || []).map((s) => s.key));
        fill('gen-dl-metals', (data.chelation_metals || []).map((m) => m.key));
        fill('gen-dl-labels', (data.labels || []).map((l) => l.key));
      })
      .catch(() => { /* 独立绘图服务没有 /api/options：保留默认「无」选项 */ });
  }

  function loadMeta() {
    fetch('/api/meta')
      .then((r) => r.json())
      .then((meta) => {
        state.meta = meta;
        fillBaseOptions(meta.standard_aa || []);
        $('meta-info').textContent = `Ketcher ${meta.ketcher_version} · pepsynth ${meta.version}`;
        if (meta.assets && meta.assets.available === false) {
          setStatus($('convert-status'), '缺少前端静态资源：' + (meta.assets.missing || []).join('、'), 'err');
        }
        if (meta.report_generation) {
          $('gen-opts').hidden = false;
          $('gen-opts2').hidden = false;
          $('gen-row').hidden = false;
          fillGenOptions();
        }
      })
      .catch((err) => {
        $('meta-info').textContent = '元数据加载失败：' + errMsg(err);
      });
  }

  function autoCheckSequence(data) {
    if (data.kind === 'residue') return `G${data.token}`;
    return `G${data.token}G`;
  }

  function updateAutoCheck(data) {
    const input = $('check-input');
    const suggestion = autoCheckSequence(data);
    if (!input.value.trim() || input.value.trim() === state.lastAutoCheck) {
      input.value = suggestion;
      state.lastAutoCheck = suggestion;
    }
  }

  function renderResult(data) {
    $('result').hidden = false;
    $('result-error').hidden = true;
    $('result-token').textContent = data.token;

    const kv = $('result-kv');
    kv.replaceChildren();
    const drawn = data.drawn;
    const add = (label, value, mono) => {
      const line = el('div', '');
      line.appendChild(el('b', '', label + '：'));
      line.appendChild(mono ? el('span', 'mono', value) : document.createTextNode(value));
      kv.appendChild(line);
    };
    add('所绘分子式', `${drawn.formula}；单同位素 ${Number(drawn.monoisotopic_mass).toFixed(4)} Da；平均 ${Number(drawn.average_mass).toFixed(2)} Da`);
    add('手性中心', `${drawn.chiral_centers} 个（已指定构型 ${drawn.defined_stereo_centers} 个）`);
    if (data.kind === 'residue') {
      add('残基式', `${data.residue_formula}；残基单同位素质量 ${Number(data.residue_monoisotopic_mass).toFixed(4)} Da（= 所绘 − H2O）`);
    } else {
      const baseInfo = (state.meta && state.meta.standard_aa || []).find((a) => a.code === data.base);
      const baseLabel = baseInfo ? `${data.base}（${baseInfo.three}，${baseInfo.cn}）` : data.base;
      add('碱基', baseLabel);
      add('差值式', `${data.delta_formula}；差值单同位素质量 ${Number(data.delta_monoisotopic_mass) >= 0 ? '+' : ''}${Number(data.delta_monoisotopic_mass).toFixed(4)} Da`);
    }
    const check = data.check;
    add('解析校验', `${check.display} → 单同位素 ${Number(check.mono_mass).toFixed(4)} Da；平均 ${Number(check.avg_mass).toFixed(4)} Da；分子式 ${check.hill_formula}`);
    add('规范 SMILES', drawn.canonical_smiles, true);

    const notes = $('result-notes');
    notes.replaceChildren();
    (data.notes || []).forEach((t) => notes.appendChild(el('div', 'note-item', '提示：' + t)));
    const warns = $('result-warnings');
    warns.replaceChildren();
    (data.warnings || []).forEach((t) => warns.appendChild(el('div', 'warn-item', '注意：' + t)));

    state.lastToken = data.token;
    state.lastResult = data;
    updateAutoCheck(data);
  }

  function showConvertError(message) {
    $('result').hidden = true;
    const box = $('result-error');
    box.textContent = message;
    box.hidden = false;
  }

  function setBusy(busy) {
    state.busy = busy;
    $('convert-btn').disabled = busy || state.peptideCanvas || !state.ready;
  }

  // F-39：画板载入整肽生成结果后不是单残基，禁止按单残基换算；清空画板后恢复。
  function setPeptideCanvas(on) {
    state.peptideCanvas = on;
    $('convert-btn').disabled = on || state.busy || !state.ready;
    $('use-token-btn').disabled = on;
    $('reset-canvas-btn').hidden = !on;
    if (on) {
      setStatus($('convert-status'), '画板已载入整肽生成结果——整肽不是单个残基，不能转换为 ProForma 片段；点击「清空/重新开始绘图」恢复残基绘制。', 'warn');
    }
  }

  async function doConvert() {
    if (!state.ready || state.busy || state.peptideCanvas) return;
    setBusy(true);
    setStatus($('convert-status'), '正在读取画布并换算…', '');
    try {
      let molfile = '';
      try {
        molfile = await window.ketcher.getMolfile();
      } catch (err) {
        showConvertError('无法从画布读取结构（画布可能为空）：' + errMsg(err));
        setStatus($('convert-status'), '未取得结构', 'err');
        return;
      }
      if (!molfile || !molfile.trim()) {
        showConvertError('画布为空：请先在左侧绘制结构，或点击上方示例。');
        setStatus($('convert-status'), '画布为空', 'err');
        return;
      }
      const kind = currentKind();
      const base = kind === 'modification' ? $('base-aa').value : '';
      const resp = await fetch('/api/convert', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ struct: molfile, format: 'molfile', kind, base }),
      });
      let data = null;
      try { data = await resp.json(); } catch (err) { data = null; }
      if (!resp.ok || !data || !data.ok) {
        showConvertError((data && data.error) ? data.error : `换算失败（HTTP ${resp.status}）`);
        setStatus($('convert-status'), '换算未通过', 'err');
        return;
      }
      renderResult(data);
      setStatus($('convert-status'), '已生成并通过内置解析校验', 'ok');
    } catch (err) {
      showConvertError('请求失败：' + errMsg(err));
      setStatus($('convert-status'), '请求失败', 'err');
    } finally {
      setBusy(false);
    }
  }

  async function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try { await navigator.clipboard.writeText(text); return true; } catch (err) { /* 回退 */ }
    }
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (err) { ok = false; }
    document.body.removeChild(ta);
    return ok;
  }

  async function loadExample(ex) {
    if (!state.ready) {
      setStatus($('convert-status'), 'Ketcher 尚未就绪，请稍候再试', 'err');
      return;
    }
    setKind(ex.mode);
    if (ex.mode === 'modification') $('base-aa').value = ex.base;
    hideResult();
    setStatus($('convert-status'), `正在载入示例：${ex.label}…`, '');
    try {
      await window.ketcher.setMolecule(ex.smiles);
      setPeptideCanvas(false);
      setStatus($('convert-status'), `已载入示例：${ex.label}；点击「转换为 ProForma 片段」`, 'ok');
    } catch (err) {
      setStatus($('convert-status'), '载入示例失败：' + errMsg(err), 'err');
    }
  }

  async function doCheck() {
    const input = $('check-input');
    const seq = input.value.trim();
    const errBox = $('check-error');
    const out = $('check-result');
    errBox.hidden = true;
    if (!seq) {
      out.hidden = true;
      errBox.textContent = '请输入 ProForma 序列。';
      errBox.hidden = false;
      return;
    }
    $('check-btn').disabled = true;
    setStatus($('check-status'), '校验中…', '');
    try {
      const resp = await fetch('/api/check', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sequence: seq }),
      });
      let data = null;
      try { data = await resp.json(); } catch (err) { data = null; }
      if (!resp.ok || !data || !data.ok) {
        out.hidden = true;
        errBox.textContent = (data && data.error) ? data.error : `校验失败（HTTP ${resp.status}）`;
        errBox.hidden = false;
        setStatus($('check-status'), '校验失败', 'err');
        return;
      }
      out.hidden = false;
      out.replaceChildren();
      out.appendChild(el('div', 'result-box', data.display));
      const kv = el('div', 'kv');
      const add = (label, value) => {
        const line = el('div', '');
        line.appendChild(el('b', '', label + '：'));
        line.appendChild(document.createTextNode(value));
        kv.appendChild(line);
      };
      add('残基数', String(data.length));
      add('单同位素质量', `${Number(data.mono_mass).toFixed(4)} Da`);
      add('平均质量', `${Number(data.avg_mass).toFixed(4)} Da`);
      add('分子式', data.formula);
      out.appendChild(kv);
      const list = el('ol', 'res-list');
      (data.residues || []).forEach((res) => {
        const mods = (res.mods && res.mods.length) ? `  [${res.mods.join('; ')}]` : '';
        list.appendChild(el('li', '', `${res.aa || '?'}${mods}`));
      });
      out.appendChild(list);
      setStatus($('check-status'), '已通过内置解析器', 'ok');
    } catch (err) {
      out.hidden = true;
      errBox.textContent = '请求失败：' + errMsg(err);
      errBox.hidden = false;
      setStatus($('check-status'), '请求失败', 'err');
    } finally {
      $('check-btn').disabled = false;
    }
  }

  const GEN_PAIR_KEY = {
    sidechain: 'lactams',
    disulfide: 'disulfides',
    staple: 'staples',
    'diaryl-ether': 'diaryl_ethers',
    triazole: 'triazoles',
    thioether: 'thioethers',
  };
  const GEN_PAIR_PLACEHOLDER = {
    sidechain: '内酰胺配对，如 1-5 或 N-2、1-C',
    disulfide: '二硫配对（Cys 位置），如 1-3 或 1-3, 2-5',
    staple: '订书肽配对（S5/R8 位置），如 4-8',
    'diaryl-ether': '二芳基醚配对（3-I-Tyr 与 Tyr），如 2-9',
    triazole: '三唑配对，如 N-2 或 3-5',
    thioether: '硫醚配对，如 2-5 或 N-6',
  };
  const splitList = (raw) => String(raw).split(/[,\s，、;；]+/).filter(Boolean);

  function generationOptions(errBox) {
    const cyc = $('gen-cyc').value;
    const options = { cyclization: cyc };
    if (GEN_PAIR_KEY[cyc]) {
      const pairs = splitList($('gen-pairs').value);
      if (!pairs.length) {
        errBox.textContent = '该环化方式需要至少一个配对位点（如 1-3）。';
        errBox.hidden = false;
        return null;
      }
      options[GEN_PAIR_KEY[cyc]] = pairs;
    }
    if (cyc === 'triazole' || cyc === 'thioether') {
      const labels = splitList($('gen-labels').value);
      if (!labels.length) {
        errBox.textContent = '三唑/硫醚环化需要反应标记（如 Azide@N, Alkyne@K1；硫醚用 Maleimide@位置）。';
        errBox.hidden = false;
        return null;
      }
    }
    // 标记与环化方式无关：螯合剂标记（DOTA@N 等）配合金属才能渲染，任何环化方式都可填
    const labels = splitList($('gen-labels').value);
    if (labels.length) options.labels = labels;
    const name = $('gen-name').value.trim();
    if (name) options.name = name;
    const protectedForm = $('gen-protected').value;
    if (protectedForm && protectedForm !== 'none') options.protected = protectedForm;
    const salts = splitList($('gen-salts').value);
    if (salts.length) options.salts = salts;
    const metals = splitList($('gen-metals').value);
    if (metals.length) options.metals = metals;
    return options;
  }

  async function doGenerate() {
    const seq = $('check-input').value.trim();
    const errBox = $('gen-error');
    const out = $('gen-result');
    errBox.hidden = true;
    if (!seq) {
      out.hidden = true;
      errBox.textContent = '请输入 ProForma 序列。';
      errBox.hidden = false;
      return;
    }
    const options = generationOptions(errBox);
    if (!options) {
      out.hidden = true;
      return;
    }
    $('gen-btn').disabled = true;
    setStatus($('gen-status'), '正在生成结构式与报告…', '');
    try {
      const resp = await fetch('/api/generate-report', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sequence: seq, options }),
      });
      let data = null;
      try { data = await resp.json(); } catch (err) { data = null; }
      if (!resp.ok || !data || !data.ok) {
        out.hidden = true;
        errBox.textContent = (data && data.error) ? data.error : `生成失败（HTTP ${resp.status}）`;
        errBox.hidden = false;
        setStatus($('gen-status'), '生成失败', 'err');
        return;
      }
      out.hidden = false;
      out.replaceChildren();
      if (data.structure_molblock && window.__pepsynthKetcherReady && window.ketcher) {
        try {
          await window.ketcher.setMolecule(data.structure_molblock);
          setPeptideCanvas(true);
        } catch (canvasErr) {
          out.appendChild(el('div', 'warn-item', '结构已生成，但载入左侧画板失败：' + errMsg(canvasErr)));
        }
      }
      if (data.structure_svg) {
        const svgBox = el('div', 'structure-svg');
        const raw = String(data.structure_svg);
        const idx = raw.indexOf('<svg');
        svgBox.innerHTML = idx >= 0 ? raw.slice(idx) : raw; // 服务端 RDKit 本地生成，无脚本
        out.appendChild(svgBox);
      }
      const kv = el('div', 'kv');
      const add = (label, value) => {
        const line = el('div', '');
        line.appendChild(el('b', '', label + '：'));
        line.appendChild(document.createTextNode(value));
        kv.appendChild(line);
      };
      add('报告版本', `${data.slug} v${data.version}（已写入工作区，主页报告列表可见）`);
      add('结构形式', data.structure_status === '已渲染' ? data.structure_form : '未渲染');
      add('规范化序列', data.proforma);
      add('残基数', String(data.length));
      if (data.mono_mass !== null && data.mono_mass !== undefined) {
        add('单同位素质量', `${Number(data.mono_mass).toFixed(4)} Da`);
      }
      if (data.avg_mass !== null && data.avg_mass !== undefined) {
        add('平均质量', `${Number(data.avg_mass).toFixed(4)} Da`);
      }
      if (data.formula) add('分子式', data.formula);
      add('证据概况', `风险项 ${data.risk_count} 项；待验证 ${data.to_verify_count} 项`);
      if (data.structure_reason) {
        out.appendChild(el('div', 'warn-item', '结构式未渲染：' + data.structure_reason));
      }
      out.appendChild(kv);
      setStatus($('gen-status'), `报告已生成：${data.slug} v${data.version}`, 'ok');
    } catch (err) {
      out.hidden = true;
      errBox.textContent = '请求失败：' + errMsg(err);
      errBox.hidden = false;
      setStatus($('gen-status'), '请求失败', 'err');
    } finally {
      $('gen-btn').disabled = false;
    }
  }

  function onReady() {
    if (state.ready) return;
    state.ready = true;
    $('convert-btn').disabled = state.peptideCanvas;
    setStatus($('convert-status'), 'Ketcher 已就绪，请绘制结构或点击示例', 'ok');
  }

  function onKetcherError(message) {
    setStatus($('convert-status'), 'Ketcher 初始化失败：' + (message || '未知错误'), 'err');
  }

  function bindEvents() {
    document.querySelectorAll('input[name="kind"]').forEach((r) => {
      r.addEventListener('change', () => setKind(currentKind()));
    });
    $('convert-btn').addEventListener('click', doConvert);
    $('reset-canvas-btn').addEventListener('click', async () => {
      if (!state.ready || !window.ketcher) return;
      try {
        // Ketcher 3.21 实例 API 没有 clear()：改用空 V2000 molblock 覆盖画布（0 原子 0 键）。
        if (typeof window.ketcher.clear === 'function') {
          await window.ketcher.clear();
        } else {
          await window.ketcher.setMolecule(['', '', '', '  0  0  0  0  0  0  0  0  0  0999 V2000', 'M  END', ''].join('\n'));
        }
      } catch (err) {
        setStatus($('convert-status'), '清空画板失败：' + errMsg(err), 'err');
        return;
      }
      setPeptideCanvas(false);
      setStatus($('convert-status'), '画板已清空，可重新绘制或点击示例', 'ok');
    });
    $('check-btn').addEventListener('click', doCheck);
    $('gen-btn').addEventListener('click', doGenerate);
    $('gen-cyc').addEventListener('change', () => {
      const cyc = $('gen-cyc').value;
      const pairs = $('gen-pairs');
      pairs.hidden = !GEN_PAIR_KEY[cyc];
      if (GEN_PAIR_KEY[cyc]) pairs.placeholder = GEN_PAIR_PLACEHOLDER[cyc];
    });
    $('check-input').addEventListener('keydown', (ev) => {
      if ((ev.ctrlKey || ev.metaKey) && ev.key === 'Enter') doCheck();
    });
    $('copy-token-btn').addEventListener('click', async () => {
      if (!state.lastToken) return;
      const ok = await copyText(state.lastToken);
      setStatus($('convert-status'), ok ? '已复制片段到剪贴板' : '复制失败，请手动选择片段文本', ok ? 'ok' : 'err');
    });
    $('use-token-btn').addEventListener('click', () => {
      if (!state.lastToken) return;
      if ($('result').hidden || !state.lastResult) return;
      const seq = autoCheckSequence(state.lastResult);
      $('check-input').value = seq;
      state.lastAutoCheck = seq;
      $('check-input').focus();
    });
    window.addEventListener('pepsynth:ketcher-ready', onReady);
    window.addEventListener('pepsynth:ketcher-error', (ev) => onKetcherError(ev.detail));
  }

  function init() {
    bindEvents();
    setKind('residue');
    loadMeta();
    if (window.__pepsynthKetcherReady && window.ketcher) {
      onReady();
    } else if (window.__pepsynthKetcherError) {
      onKetcherError(window.__pepsynthKetcherError);
    } else {
      const started = Date.now();
      const timer = setInterval(() => {
        if (window.ketcher && window.__pepsynthKetcherReady) {
          clearInterval(timer);
          onReady();
        } else if (window.__pepsynthKetcherError || Date.now() - started > 60000) {
          clearInterval(timer);
          if (window.__pepsynthKetcherError) onKetcherError(window.__pepsynthKetcherError);
        }
      }, 250);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
