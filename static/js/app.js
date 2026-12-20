(() => {
  'use strict';

  const API_BASE = '/api/v1';
  const ASSET_BASE = '/assets/sample-previews';
  const POLL_INTERVAL_MS = 800;
  const MAX_POLL_FAILURES = 3;
  const TASK_STORAGE_KEY = 'crop_agent_last_task_v1';
  const STEP_ORDER = ['validate_input', 'load_sample', 'segment_crops', 'calculate_area', 'generate_report'];
  const STEP_LABELS = {
    queued: '等待运行',
    validate_input: '校验参数',
    load_sample: '读取样本',
    segment_crops: '生成分类掩膜',
    calculate_area: '计算面积',
    generate_report: '生成报告',
    completed: '完成',
  };
  const STATUS_LABELS = {
    queued: '已排队',
    running: '运行中',
    succeeded: '已完成',
    failed: '失败',
  };
  const STATUS_TONES = {
    queued: 'pending',
    running: 'running',
    succeeded: 'succeeded',
    failed: 'failed',
  };

  const state = {
    samples: [],
    currentSample: null,
    health: null,
    modelId: '',
    taskId: null,
    taskActive: false,
    pollTimer: null,
    pollFailures: 0,
    taskSampleId: null,
    resultsTaskId: null,
    resultRequestSeq: 0,
  };

  function byId(id) {
    return document.getElementById(id);
  }

  function setBadge(node, text, tone) {
    if (!node) return;
    node.textContent = text;
    node.className = 'badge badge-' + tone;
  }

  function setGlobalError(message) {
    const node = byId('global-error');
    if (!node) return;
    node.textContent = message;
    node.classList.remove('hidden');
  }

  function clearGlobalError() {
    const node = byId('global-error');
    if (!node) return;
    node.textContent = '';
    node.classList.add('hidden');
  }

  function makeApiError(message, status, code, requestId) {
    const error = new Error(message);
    error.httpStatus = status;
    error.code = code || '';
    error.requestId = requestId || '';
    return error;
  }

  async function readJsonResponse(response) {
    let payload = null;
    try {
      payload = await response.json();
    } catch (ignored) {
      payload = null;
    }
    if (!response.ok) {
      const apiError = payload && payload.error ? payload.error : {};
      let message = apiError.message || ('请求失败（HTTP ' + response.status + '）');
      if (apiError.code) message += '（' + apiError.code + '）';
      if (payload && payload.request_id) message += ' · request_id: ' + payload.request_id;
      throw makeApiError(message, response.status, apiError.code, payload && payload.request_id);
    }
    return payload;
  }

  function updateSubmitState() {
    const submitButton = byId('submit-task');
    const sampleSelect = byId('sample-select');
    const reportMode = byId('report-mode');
    const healthOk = Boolean(state.health && state.health.status === 'ok');
    const canSubmit = Boolean(state.currentSample) && healthOk && !state.taskActive;
    if (submitButton) submitButton.disabled = !canSubmit;
    if (sampleSelect) sampleSelect.disabled = state.samples.length === 0 || state.taskActive;
    if (reportMode) reportMode.disabled = state.taskActive;
  }

  function setTaskActive(active) {
    state.taskActive = Boolean(active);
    const submitButton = byId('submit-task');
    if (submitButton) submitButton.textContent = state.taskActive ? '任务运行中…' : '提交分析任务';
    updateSubmitState();
  }

  function setTaskProgress(progress, stepText) {
    const value = Math.max(0, Math.min(100, Number(progress) || 0));
    const bar = byId('task-progress-bar');
    if (bar) bar.style.width = value + '%';
    const percent = byId('task-progress-text');
    if (percent) percent.textContent = Math.round(value) + '%';
    const step = byId('task-step-text');
    if (step && stepText) step.textContent = stepText;
  }

  function showTaskError(message) {
    const node = byId('task-error');
    if (!node) return;
    node.textContent = message;
    node.classList.remove('hidden');
  }

  function hideTaskError() {
    const node = byId('task-error');
    if (!node) return;
    node.textContent = '';
    node.classList.add('hidden');
  }

  function showResultNote() {
    const node = byId('task-result-note');
    if (node) node.classList.remove('hidden');
  }

  function hideResultNote() {
    const node = byId('task-result-note');
    if (node) node.classList.add('hidden');
  }

  const FALLBACK_CLASS_COLORS = {
    '0': [189, 189, 189],
    '1': [244, 208, 63],
    '2': [46, 204, 113],
    '255': [0, 0, 0],
  };
  const MAX_BAR_HEIGHT_PX = 150;

  function setText(id, text) {
    const node = byId(id);
    if (node) node.textContent = text;
  }

  function parseHexColor(value) {
    const match = /^#([0-9a-fA-F]{6})$/.exec(String(value || '').trim());
    if (!match) return null;
    const hex = match[1];
    return [parseInt(hex.slice(0, 2), 16), parseInt(hex.slice(2, 4), 16), parseInt(hex.slice(4, 6), 16)];
  }

  function safeColor(value, fallback) {
    return /^#[0-9a-fA-F]{6}$/.test(String(value || '')) ? String(value) : fallback;
  }

  function formatNumber(value, digits) {
    const number = Number(value);
    if (!Number.isFinite(number)) return '—';
    return number.toLocaleString('zh-CN', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });
  }

  function formatInteger(value) {
    return formatNumber(value, 0);
  }

  function formatBeijingTime(value) {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return String(value);
    try {
      return new Intl.DateTimeFormat('zh-CN', {
        timeZone: 'Asia/Shanghai',
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false,
      }).format(date);
    } catch (ignored) {
      return date.toLocaleString();
    }
  }

  function appendDownloadParam(value) {
    if (!value || typeof value !== 'string') return '#';
    return value + (value.indexOf('?') === -1 ? '?' : '&') + 'download=1';
  }

  function setDownloadLink(id, url) {
    const node = byId(id);
    if (!node) return;
    if (!url || url === '#') {
      node.setAttribute('href', '#');
      node.classList.add('is-disabled');
      node.setAttribute('aria-disabled', 'true');
      return;
    }
    node.setAttribute('href', url);
    node.classList.remove('is-disabled');
    node.removeAttribute('aria-disabled');
  }

  function escapeHtml(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (char) => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    }[char]));
  }

  function formatInlineMarkdown(value) {
    return escapeHtml(value)
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  }

  function splitMarkdownTableRow(line) {
    let text = String(line || '').trim();
    if (text.startsWith('|')) text = text.slice(1);
    if (text.endsWith('|')) text = text.slice(0, -1);
    return text.split('|').map((cell) => cell.trim());
  }

  function isMarkdownTableSeparator(line) {
    return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(String(line || ''));
  }

  function isMarkdownBlockStart(lines, index) {
    const line = lines[index];
    if (!line || !line.trim()) return true;
    if (/^(#{1,6})\s+/.test(line)) return true;
    if (/^\s*[-*]\s+/.test(line)) return true;
    if (/^\s*\d+\.\s+/.test(line)) return true;
    return line.includes('|') && index + 1 < lines.length && isMarkdownTableSeparator(lines[index + 1]);
  }

  function renderMarkdown(markdown) {
    const lines = String(markdown || '').replace(/\r\n?/g, '\n').split('\n');
    const output = [];
    let index = 0;

    while (index < lines.length) {
      const line = lines[index];
      if (!line.trim()) {
        index += 1;
        continue;
      }

      const heading = line.match(/^(#{1,6})\s+(.*)$/);
      if (heading) {
        const level = heading[1].length;
        output.push('<h' + level + '>' + formatInlineMarkdown(heading[2]) + '</h' + level + '>');
        index += 1;
        continue;
      }

      if (line.includes('|') && index + 1 < lines.length && isMarkdownTableSeparator(lines[index + 1])) {
        const headers = splitMarkdownTableRow(line);
        index += 2;
        const rows = [];
        while (index < lines.length && lines[index].trim() && lines[index].includes('|')) {
          rows.push(splitMarkdownTableRow(lines[index]));
          index += 1;
        }
        const headHtml = headers.map((cell) => '<th>' + formatInlineMarkdown(cell) + '</th>').join('');
        const rowsHtml = rows.map((row) => '<tr>' + headers.map((_, cellIndex) => '<td>' + formatInlineMarkdown(row[cellIndex] || '') + '</td>').join('') + '</tr>').join('');
        output.push('<div class="report-table-wrap"><table class="report-table"><thead><tr>' + headHtml + '</tr></thead><tbody>' + rowsHtml + '</tbody></table></div>');
        continue;
      }

      if (/^\s*[-*]\s+/.test(line)) {
        const items = [];
        while (index < lines.length && /^\s*[-*]\s+/.test(lines[index])) {
          items.push(lines[index].replace(/^\s*[-*]\s+/, ''));
          index += 1;
        }
        output.push('<ul>' + items.map((item) => '<li>' + formatInlineMarkdown(item) + '</li>').join('') + '</ul>');
        continue;
      }

      if (/^\s*\d+\.\s+/.test(line)) {
        const items = [];
        while (index < lines.length && /^\s*\d+\.\s+/.test(lines[index])) {
          items.push(lines[index].replace(/^\s*\d+\.\s+/, ''));
          index += 1;
        }
        output.push('<ol>' + items.map((item) => '<li>' + formatInlineMarkdown(item) + '</li>').join('') + '</ol>');
        continue;
      }

      const paragraph = [line.trim()];
      index += 1;
      while (index < lines.length && !isMarkdownBlockStart(lines, index)) {
        paragraph.push(lines[index].trim());
        index += 1;
      }
      output.push('<p>' + formatInlineMarkdown(paragraph.join(' ')) + '</p>');
    }

    return output.join('');
  }

  function setMaskStatus(text, isError, visible) {
    const node = byId('mask-status');
    if (!node) return;
    node.textContent = text;
    node.classList.toggle('hidden', !visible);
    node.classList.toggle('is-error', Boolean(isError));
  }

  function saveStoredTask(taskId, sampleId) {
    try {
      window.sessionStorage.setItem(TASK_STORAGE_KEY, JSON.stringify({
        task_id: taskId,
        sample_id: sampleId || '',
      }));
    } catch (ignored) {}
  }

  function readStoredTask() {
    try {
      const raw = window.sessionStorage.getItem(TASK_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed.task_id !== 'string' || !parsed.task_id) return null;
      return {
        task_id: parsed.task_id,
        sample_id: typeof parsed.sample_id === 'string' ? parsed.sample_id : '',
      };
    } catch (ignored) {
      return null;
    }
  }

  function clearStoredTask() {
    try {
      window.sessionStorage.removeItem(TASK_STORAGE_KEY);
    } catch (ignored) {}
  }

  function resetResults() {
    clearStoredTask();
    state.resultsTaskId = null;
    state.resultRequestSeq += 1;
    const panel = byId('results-panel');
    if (panel) panel.classList.add('hidden');
    const loading = byId('results-loading');
    if (loading) loading.classList.add('hidden');
    const error = byId('results-error');
    if (error) {
      error.textContent = '';
      error.classList.add('hidden');
    }
    const reload = byId('reload-results');
    if (reload) reload.classList.add('hidden');
    const content = byId('results-content');
    if (content) content.classList.add('hidden');
    const legend = byId('result-legend');
    if (legend) legend.innerHTML = '';
    const tableBody = byId('area-table-body');
    if (tableBody) tableBody.innerHTML = '';
    const chart = byId('area-chart');
    if (chart) chart.innerHTML = '';
    const report = byId('report-content');
    if (report) report.innerHTML = '';
    const frame = byId('mask-preview-frame');
    if (frame) {
      frame.classList.remove('has-mask', 'hide-rgb', 'rgb-missing');
      delete frame.dataset.maskRequestKey;
    }
    const rgb = byId('result-rgb-backdrop');
    if (rgb) {
      rgb.onload = null;
      rgb.onerror = null;
      rgb.removeAttribute('src');
    }
    const canvas = byId('mask-overlay-canvas');
    if (canvas) {
      canvas.width = 1;
      canvas.height = 1;
    }
    setMaskStatus('等待分类结果…', false, true);
    setDownloadLink('download-mask', '#');
    setDownloadLink('download-area-csv', '#');
    setDownloadLink('download-report-md', '#');
    setDownloadLink('download-task-json', '#');
    setText('result-task-id', '任务：—');
    setText('result-generated-at', '完成时间：—');
    setText('mask-meta', '—');
    setText('result-valid-area', '—');
    setText('result-valid-pixels', '—');
    setText('result-ignore-area', '—');
    setText('result-ignore-pixels', '—');
    setText('result-pixel-size', '—');
    setText('result-pixel-area', '—');
    setBadge(byId('report-mode-badge'), '生成模式：—', 'muted');
  }

  function showResultsLoading(taskId) {
    const panel = byId('results-panel');
    if (panel) panel.classList.remove('hidden');
    const loading = byId('results-loading');
    if (loading) loading.classList.remove('hidden');
    const error = byId('results-error');
    if (error) {
      error.textContent = '';
      error.classList.add('hidden');
    }
    const reload = byId('reload-results');
    if (reload) reload.classList.add('hidden');
    const content = byId('results-content');
    if (content) content.classList.add('hidden');
    setText('result-task-id', '任务：' + taskId);
    setText('result-generated-at', '完成时间：加载中…');
  }

  function showResultsError(taskId, message) {
    const panel = byId('results-panel');
    if (panel) panel.classList.remove('hidden');
    const loading = byId('results-loading');
    if (loading) loading.classList.add('hidden');
    const content = byId('results-content');
    if (content) content.classList.add('hidden');
    const error = byId('results-error');
    if (error) {
      error.textContent = '结果加载失败：' + message;
      error.classList.remove('hidden');
    }
    const reload = byId('reload-results');
    if (reload) reload.classList.remove('hidden');
    setText('result-task-id', '任务：' + taskId);
    setText('result-generated-at', '完成时间：—');
  }

  function resultClassColors(seg) {
    const colors = {};
    (Array.isArray(seg && seg.classes) ? seg.classes : []).forEach((cls) => {
      colors[String(cls.id)] = safeColor(cls.color, '#bdbdbd');
    });
    if (seg && seg.ignore_class) {
      colors[String(seg.ignore_class.id)] = safeColor(seg.ignore_class.color, '#000000');
    }
    return colors;
  }

  function renderResultLegend(seg) {
    const container = byId('result-legend');
    if (!container) return;
    container.innerHTML = '';
    const counts = (seg && seg.pixel_counts) || {};
    const items = [];
    if (seg && Array.isArray(seg.classes)) items.push.apply(items, seg.classes);
    if (seg && seg.ignore_class) items.push(seg.ignore_class);
    items.forEach((cls) => {
      const item = document.createElement('span');
      item.className = 'legend-item';
      const swatch = document.createElement('span');
      swatch.className = 'legend-swatch';
      swatch.style.backgroundColor = safeColor(cls.color, '#bdbdbd');
      const label = document.createElement('span');
      const count = counts[String(cls.id)];
      let text = cls.id + ' · ' + (cls.name || '未知类别');
      if (count !== undefined) text += ' · ' + formatInteger(count) + ' 像元';
      label.textContent = text;
      item.appendChild(swatch);
      item.appendChild(label);
      container.appendChild(item);
    });
  }

  function renderAreaSummary(area) {
    setText('result-valid-area', formatNumber(area.valid_area_km2, 4) + ' km²');
    setText('result-valid-pixels', formatInteger(area.valid_pixels));
    setText('result-ignore-area', formatNumber(area.ignore_area_km2, 4) + ' km²');
    setText('result-ignore-pixels', formatInteger(area.ignore_pixels));
    setText('result-pixel-size', formatNumber(area.pixel_size_m, Number(area.pixel_size_m) % 1 === 0 ? 0 : 2) + ' m');
    setText('result-pixel-area', formatInteger(area.pixel_area_m2) + ' m²');
    setText('result-generated-at', '完成时间：' + formatBeijingTime(area.generated_at));
  }

  function appendAreaRow(tableBody, name, pixels, areaKm2, ratioText, color, isIgnore) {
    const row = document.createElement('tr');
    if (isIgnore) row.className = 'ignore-row';
    const classCell = document.createElement('td');
    const classWrap = document.createElement('span');
    classWrap.className = 'cell-class';
    const swatch = document.createElement('span');
    swatch.className = 'cell-swatch';
    swatch.style.backgroundColor = safeColor(color, '#bdbdbd');
    const nameNode = document.createElement('span');
    nameNode.textContent = name;
    classWrap.appendChild(swatch);
    classWrap.appendChild(nameNode);
    classCell.appendChild(classWrap);

    const pixelsCell = document.createElement('td');
    pixelsCell.className = 'numeric';
    pixelsCell.textContent = formatInteger(pixels);

    const areaCell = document.createElement('td');
    areaCell.className = 'numeric';
    areaCell.textContent = formatNumber(areaKm2, 4);

    const ratioCell = document.createElement('td');
    ratioCell.className = 'numeric';
    ratioCell.textContent = ratioText;

    row.appendChild(classCell);
    row.appendChild(pixelsCell);
    row.appendChild(areaCell);
    row.appendChild(ratioCell);
    tableBody.appendChild(row);
  }

  function renderAreaTable(area, seg) {
    const tableBody = byId('area-table-body');
    if (!tableBody) return;
    tableBody.innerHTML = '';
    const colors = resultClassColors(seg);
    const classes = Array.isArray(area.classes) ? area.classes : [];
    classes.forEach((item) => {
      appendAreaRow(
        tableBody,
        item.name || ('类别 ' + item.class_id),
        item.pixels,
        item.area_km2,
        formatNumber(item.ratio_percent, 2) + '%',
        colors[String(item.class_id)],
        false
      );
    });
    const ignoreClass = (seg && seg.ignore_class) || { id: 255, name: '忽略/不确定', color: '#000000' };
    appendAreaRow(
      tableBody,
      ignoreClass.name || '忽略/不确定',
      area.ignore_pixels,
      area.ignore_area_km2,
      '不计入',
      colors[String(ignoreClass.id)] || ignoreClass.color,
      true
    );
  }

  function renderAreaChart(area, seg) {
    const chart = byId('area-chart');
    if (!chart) return;
    chart.innerHTML = '';
    const colors = resultClassColors(seg);
    const classes = Array.isArray(area.classes) ? area.classes : [];
    if (!classes.length) {
      const empty = document.createElement('p');
      empty.className = 'muted';
      empty.textContent = '没有可展示的有效类别。';
      chart.appendChild(empty);
      return;
    }
    const ariaParts = [];
    classes.forEach((item) => {
      const ratio = Math.max(0, Math.min(100, Number(item.ratio_percent) || 0));
      const color = colors[String(item.class_id)] || '#2f6b4f';
      const column = document.createElement('div');
      column.className = 'bar-column';
      column.title = (item.name || ('类别 ' + item.class_id)) + '：' + formatNumber(item.area_km2, 4) + ' km²，' + formatNumber(item.ratio_percent, 2) + '%';
      ariaParts.push((item.name || ('类别 ' + item.class_id)) + ' ' + formatNumber(item.ratio_percent, 2) + '%');

      const value = document.createElement('span');
      value.className = 'bar-value';
      value.textContent = formatNumber(item.ratio_percent, 2) + '%';

      const track = document.createElement('div');
      track.className = 'bar-track';
      const fill = document.createElement('div');
      fill.className = 'bar-fill';
      fill.style.backgroundColor = color;
      fill.style.height = (ratio / 100 * MAX_BAR_HEIGHT_PX) + 'px';
      if (ratio === 0) fill.style.minHeight = '0';
      track.appendChild(fill);

      const label = document.createElement('span');
      label.className = 'bar-label';
      label.textContent = item.name || ('类别 ' + item.class_id);

      column.appendChild(value);
      column.appendChild(track);
      column.appendChild(label);
      chart.appendChild(column);
    });
    chart.setAttribute('aria-label', '有效类别面积占比柱状图：' + ariaParts.join('，'));
  }

  function renderReport(report) {
    const mode = String((report && report.generation_mode) || 'unknown');
    const tone = mode === 'llm' ? 'ok' : (mode === 'mock' ? 'pending' : 'muted');
    setBadge(byId('report-mode-badge'), '生成模式：' + mode, tone);
    const content = byId('report-content');
    if (!content) return;
    const markdown = String((report && report.content) || '');
    content.innerHTML = markdown.trim() ? renderMarkdown(markdown) : '<p class="muted">报告正文为空。</p>';
  }

  function colorizeMask(seg, taskId) {
    return new Promise((resolve, reject) => {
      const canvas = byId('mask-overlay-canvas');
      const frame = byId('mask-preview-frame');
      if (!canvas || !seg || !seg.mask_url) {
        reject(new Error('掩膜地址缺失'));
        return;
      }
      const requestKey = taskId + ':' + seg.mask_url;
      if (frame) frame.dataset.maskRequestKey = requestKey;
      setMaskStatus('正在渲染分类掩膜…', false, true);
      if (frame) frame.classList.remove('has-mask');
      const image = new Image();
      image.onload = () => {
        if (frame && frame.dataset.maskRequestKey !== requestKey) {
          resolve();
          return;
        }
        try {
          const width = Number(seg.mask_width) || image.naturalWidth;
          const height = Number(seg.mask_height) || image.naturalHeight;
          if (!width || !height) throw new Error('掩膜尺寸无效');
          const offscreen = document.createElement('canvas');
          offscreen.width = width;
          offscreen.height = height;
          const offCtx = offscreen.getContext('2d', { willReadFrequently: true });
          if (!offCtx) throw new Error('浏览器不支持 Canvas 2D');
          offCtx.drawImage(image, 0, 0, width, height);
          const imageData = offCtx.getImageData(0, 0, width, height);
          const pixels = imageData.data;
          const palette = {};
          (Array.isArray(seg.classes) ? seg.classes : []).forEach((cls) => {
            palette[String(cls.id)] = parseHexColor(cls.color) || FALLBACK_CLASS_COLORS[String(cls.id)] || null;
          });
          const ignore = seg.ignore_class || { id: 255, color: '#000000' };
          const ignoreId = Number(ignore.id);
          const ignoreColor = parseHexColor(ignore.color) || [0, 0, 0];
          for (let i = 0; i < pixels.length; i += 4) {
            const value = pixels[i];
            if (value === ignoreId) {
              pixels[i] = ignoreColor[0];
              pixels[i + 1] = ignoreColor[1];
              pixels[i + 2] = ignoreColor[2];
              pixels[i + 3] = 150;
            } else {
              const color = palette[String(value)];
              if (color) {
                pixels[i] = color[0];
                pixels[i + 1] = color[1];
                pixels[i + 2] = color[2];
                pixels[i + 3] = 255;
              } else {
                pixels[i + 3] = 0;
              }
            }
          }
          offCtx.putImageData(imageData, 0, 0);
          canvas.width = width;
          canvas.height = height;
          const ctx = canvas.getContext('2d');
          if (!ctx) throw new Error('浏览器不支持 Canvas 2D');
          ctx.clearRect(0, 0, width, height);
          ctx.drawImage(offscreen, 0, 0);
          if (frame) frame.classList.add('has-mask');
          setMaskStatus('', false, false);
          resolve();
        } catch (error) {
          reject(error);
        }
      };
      image.onerror = () => reject(new Error('分类掩膜 PNG 加载失败'));
      image.src = seg.mask_url;
    });
  }

  function renderResults(taskId, seg, area, report) {
    setText('result-task-id', '任务：' + taskId);
    renderAreaSummary(area);
    renderResultLegend(seg);
    renderAreaTable(area, seg);
    renderAreaChart(area, seg);
    renderReport(report);

    setDownloadLink('download-mask', seg.download_url || appendDownloadParam(seg.mask_url));
    setDownloadLink('download-area-csv', appendDownloadParam(area.csv_url));
    setDownloadLink('download-report-md', appendDownloadParam(report.download_url));
    setDownloadLink('download-task-json', API_BASE + '/tasks/' + encodeURIComponent(taskId) + '/files/task.json?download=1');

    const frame = byId('mask-preview-frame');
    if (frame) frame.classList.remove('rgb-missing', 'hide-rgb');
    const rgbToggle = byId('overlay-rgb-toggle');
    if (rgbToggle) rgbToggle.checked = true;
    const baseMeta = seg.mask_width + ' × ' + seg.mask_height + ' · ' + (seg.crs || '—') + ' · ' + (seg.pixel_size_m || area.pixel_size_m || '—') + ' m';
    setText('mask-meta', baseMeta);
    const rgb = byId('result-rgb-backdrop');
    const sampleId = state.taskSampleId || (state.currentSample && state.currentSample.sample_id) || '';
    if (rgb && sampleId) {
      rgb.onload = () => {
        if (frame) frame.classList.remove('rgb-missing');
        setText('mask-meta', baseMeta);
      };
      rgb.onerror = () => {
        if (frame) frame.classList.add('rgb-missing');
        setText('mask-meta', baseMeta + ' · RGB 底图不可用');
      };
      rgb.src = ASSET_BASE + '/' + encodeURIComponent(sampleId) + '/rgb';
    }

    const loading = byId('results-loading');
    if (loading) loading.classList.add('hidden');
    const error = byId('results-error');
    if (error) {
      error.textContent = '';
      error.classList.add('hidden');
    }
    const reload = byId('reload-results');
    if (reload) reload.classList.add('hidden');
    const content = byId('results-content');
    if (content) content.classList.remove('hidden');
    const panel = byId('results-panel');
    if (panel) panel.classList.remove('hidden');

    colorizeMask(seg, taskId).catch((error) => {
      if (state.resultsTaskId !== taskId) return;
      if (frame) frame.classList.remove('has-mask');
      setMaskStatus('分类掩膜显示失败：' + error.message, true, true);
    });
  }

  async function loadResults(taskId) {
    if (!taskId) return;
    const requestSeq = ++state.resultRequestSeq;
    state.resultsTaskId = taskId;
    showResultsLoading(taskId);
    const note = byId('task-result-note');
    if (note) note.textContent = '任务已完成，正在加载分类结果与分析报告…';
    try {
      const base = API_BASE + '/tasks/' + encodeURIComponent(taskId);
      const responses = await Promise.all([
        fetch(base + '/segmentation', { cache: 'no-store' }),
        fetch(base + '/area', { cache: 'no-store' }),
        fetch(base + '/report', { cache: 'no-store' }),
      ]);
      const payloads = await Promise.all([
        readJsonResponse(responses[0]),
        readJsonResponse(responses[1]),
        readJsonResponse(responses[2]),
      ]);
      if (requestSeq !== state.resultRequestSeq || state.taskId !== taskId) return;
      renderResults(taskId, payloads[0], payloads[1], payloads[2]);
      if (note) note.textContent = '任务已完成，分类结果与分析报告已加载。';
      const panel = byId('results-panel');
      if (panel && typeof panel.scrollIntoView === 'function') {
        panel.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    } catch (error) {
      if (requestSeq !== state.resultRequestSeq) return;
      showResultsError(taskId, error.message);
      if (note) note.textContent = '任务已完成，但结果加载失败，请查看下方提示并重新加载。';
    }
  }
  function resetDag() {
    document.querySelectorAll('#dag-steps li').forEach((item) => {
      item.classList.remove('done', 'current', 'failed');
    });
  }

  function renderDag(status, currentStep) {
    resetDag();
    const currentIndex = STEP_ORDER.indexOf(currentStep);
    document.querySelectorAll('#dag-steps li').forEach((item) => {
      const step = item.getAttribute('data-step');
      const stepIndex = STEP_ORDER.indexOf(step);
      if (status === 'succeeded' || stepIndex < currentIndex) {
        item.classList.add('done');
      } else if (status === 'failed' && step === currentStep) {
        item.classList.add('failed');
      } else if (status === 'running' && step === currentStep) {
        item.classList.add('current');
      }
    });
  }

  function renderTaskStatus(task) {
    const status = task.status || 'queued';
    const progress = Number(task.progress) || 0;
    const currentStep = task.current_step || 'queued';
    const statusBadge = byId('task-status-badge');
    if (statusBadge) setBadge(statusBadge, STATUS_LABELS[status] || status, STATUS_TONES[status] || 'muted');
    const taskIdNode = byId('task-id');
    if (taskIdNode) taskIdNode.textContent = '任务 ID：' + (task.task_id || '—');
    setTaskProgress(progress, STEP_LABELS[currentStep] || currentStep);
    const messageNode = byId('task-message');
    if (messageNode) messageNode.textContent = task.message || '';
    renderDag(status, currentStep);

    if (status === 'failed') {
      const error = task.error || {};
      let message = '任务失败：' + (error.message || '未知错误');
      if (error.code) message += '（' + error.code + '）';
      showTaskError(message);
      hideResultNote();
    } else {
      hideTaskError();
      if (status === 'succeeded') {
        showResultNote();
        loadResults(task.task_id);
      } else {
        hideResultNote();
      }
    }
  }

  function renderLegend(sample) {
    const container = byId('class-legend');
    if (!container) return;
    container.innerHTML = '';
    const classes = [];
    if (Array.isArray(sample.classes)) classes.push.apply(classes, sample.classes);
    if (sample.ignore_class) classes.push(sample.ignore_class);
    classes.forEach((cls) => {
      const item = document.createElement('span');
      item.className = 'legend-item';
      const swatch = document.createElement('span');
      swatch.className = 'legend-swatch';
      const color = String(cls.color || '');
      swatch.style.backgroundColor = /^#[0-9a-fA-F]{6}$/.test(color) ? color : '#bdbdbd';
      const label = document.createElement('span');
      label.textContent = (cls.id !== undefined ? cls.id + ' · ' : '') + (cls.name || '未知类别');
      item.appendChild(swatch);
      item.appendChild(label);
      container.appendChild(item);
    });
  }

  function loadPreview(imgId, statusId, sampleId, assetName) {
    const img = byId(imgId);
    const status = byId(statusId);
    if (!img || !status) return;
    const requestKey = sampleId + ':' + assetName;
    img.dataset.requestKey = requestKey;
    img.classList.remove('is-loaded');
    img.removeAttribute('src');
    status.textContent = '加载预览中…';
    status.classList.remove('hidden', 'is-error');
    const url = ASSET_BASE + '/' + encodeURIComponent(sampleId) + '/' + assetName;
    img.onload = () => {
      if (img.dataset.requestKey !== requestKey) return;
      img.classList.add('is-loaded');
      status.classList.add('hidden');
    };
    img.onerror = () => {
      if (img.dataset.requestKey !== requestKey) return;
      img.classList.remove('is-loaded');
      status.textContent = '预览加载失败，请确认本地预览文件存在';
      status.classList.remove('hidden');
      status.classList.add('is-error');
    };
    img.src = url;
  }

  function setSample(sampleId) {
    const sample = state.samples.find((item) => item.sample_id === sampleId) || null;
    state.currentSample = sample;
    if (!sample) {
      updateSubmitState();
      return;
    }
    const metadata = {
      'meta-sample-id': sample.sample_id || '—',
      'meta-region': sample.region || '—',
      'meta-date': sample.acquire_date || '—',
      'meta-image-id': sample.image_id || '—',
      'meta-crs': sample.crs || '—',
      'meta-resolution': sample.pixel_size_m ? sample.pixel_size_m + ' m' : '—',
    };
    Object.keys(metadata).forEach((id) => {
      const node = byId(id);
      if (node) node.textContent = metadata[id];
    });
    renderLegend(sample);
    loadPreview('rgb-preview', 'rgb-status', sample.sample_id, 'rgb');
    loadPreview('ndvi-preview', 'ndvi-status', sample.sample_id, 'ndvi');
    updateSubmitState();
  }

  function buildTaskRequest() {
    const mode = byId('report-mode') ? byId('report-mode').value : 'primary';
    return {
      sample_id: state.currentSample.sample_id,
      options: {
        model_id: state.modelId || 'rf_v1_20261218',
        use_llm_report: mode !== 'template',
        llm_mode: mode === 'mock' ? 'mock' : 'primary',
      },
    };
  }

  async function loadHealth() {
    try {
      const response = await fetch(API_BASE + '/health', { cache: 'no-store' });
      const health = await readJsonResponse(response);
      state.health = health;
      state.modelId = health.model_id || 'rf_v1_20261218';
      setBadge(byId('health-badge'), health.status === 'ok' ? '服务正常' : '服务降级', health.status === 'ok' ? 'ok' : 'running');
      setBadge(byId('model-badge'), health.model_ready ? '模型已就绪' : '模型未就绪', health.model_ready ? 'ok' : 'failed');
      if (health.llm_configured) {
        setBadge(byId('llm-badge'), 'DeepSeek 已配置', 'ok');
      } else if (health.mock_mode_available) {
        setBadge(byId('llm-badge'), 'Mock 可用（未配置 Key）', 'muted');
      } else {
        setBadge(byId('llm-badge'), 'LLM/Mock 不可用', 'failed');
      }
      const modelNode = byId('model-id');
      if (modelNode) modelNode.textContent = state.modelId;
      updateSubmitState();
    } catch (error) {
      setGlobalError('无法连接本地 API：' + error.message + '。请确认已在仓库根目录运行 python -X utf8 app.py。');
      setBadge(byId('health-badge'), '连接失败', 'failed');
      setBadge(byId('model-badge'), '模型未知', 'muted');
      setBadge(byId('llm-badge'), 'LLM 未知', 'muted');
      updateSubmitState();
    }
  }

  async function loadSamples() {
    const select = byId('sample-select');
    try {
      const response = await fetch(API_BASE + '/samples', { cache: 'no-store' });
      const payload = await readJsonResponse(response);
      state.samples = Array.isArray(payload.samples) ? payload.samples : [];
      if (!state.samples.length) {
        if (select) {
          select.innerHTML = '<option value="">暂无可用样本</option>';
          select.disabled = true;
        }
        updateSubmitState();
        return;
      }
      if (select) {
        select.innerHTML = '';
        state.samples.forEach((sample) => {
          const option = document.createElement('option');
          option.value = sample.sample_id;
          option.textContent = sample.title + ' · ' + sample.sample_id;
          select.appendChild(option);
        });
        select.disabled = false;
        select.value = state.samples[0].sample_id;
      }
      setSample(state.samples[0].sample_id);
    } catch (error) {
      if (select) {
        select.innerHTML = '<option value="">样本加载失败</option>';
        select.disabled = true;
      }
      setGlobalError('样本加载失败：' + error.message);
      updateSubmitState();
    }
  }

  function schedulePoll(delay) {
    window.clearTimeout(state.pollTimer);
    state.pollTimer = window.setTimeout(pollTask, delay);
  }

  async function pollTask() {
    if (!state.taskId) return;
    try {
      const response = await fetch(API_BASE + '/tasks/' + encodeURIComponent(state.taskId), { cache: 'no-store' });
      const task = await readJsonResponse(response);
      state.pollFailures = 0;
      renderTaskStatus(task);
      if (task.status === 'queued' || task.status === 'running') {
        schedulePoll(POLL_INTERVAL_MS);
      } else {
        setTaskActive(false);
      }
    } catch (error) {
      if (error.httpStatus === 404) {
        showTaskError('任务不存在：' + error.message);
        setBadge(byId('task-status-badge'), '任务不存在', 'failed');
        setTaskActive(false);
        return;
      }
      state.pollFailures += 1;
      if (state.pollFailures >= MAX_POLL_FAILURES) {
        showTaskError('轮询任务状态失败：' + error.message);
        setBadge(byId('task-status-badge'), '状态未知', 'failed');
        setTaskActive(false);
      } else {
        const messageNode = byId('task-message');
        if (messageNode) messageNode.textContent = '暂时无法获取任务状态，正在重试…';
        schedulePoll(POLL_INTERVAL_MS);
      }
    }
  }

  async function submitTask() {
    if (state.taskActive || !state.currentSample) return;
    window.clearTimeout(state.pollTimer);
    state.taskId = null;
    state.taskSampleId = state.currentSample.sample_id;
    state.pollFailures = 0;
    clearGlobalError();
    hideTaskError();
    hideResultNote();
    resetResults();
    resetDag();
    setTaskActive(true);
    setBadge(byId('task-status-badge'), '提交中', 'running');
    const taskIdNode = byId('task-id');
    if (taskIdNode) taskIdNode.textContent = '任务 ID：—';
    setTaskProgress(0, '提交任务');
    const messageNode = byId('task-message');
    if (messageNode) messageNode.textContent = '正在提交分析任务…';

    try {
      const response = await fetch(API_BASE + '/tasks', {
        method: 'POST',
        cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildTaskRequest()),
      });
      const task = await readJsonResponse(response);
      state.taskId = task.task_id;
      saveStoredTask(task.task_id, state.taskSampleId);
      if (taskIdNode) taskIdNode.textContent = '任务 ID：' + task.task_id;
      setBadge(byId('task-status-badge'), STATUS_LABELS[task.status] || task.status, STATUS_TONES[task.status] || 'pending');
      if (messageNode) messageNode.textContent = '任务已排队，正在等待 Worker 执行…';
      schedulePoll(0);
    } catch (error) {
      showTaskError('提交任务失败：' + error.message);
      setBadge(byId('task-status-badge'), '提交失败', 'failed');
      setTaskProgress(0, '提交失败');
      setTaskActive(false);
    }
  }

  async function resumeSavedTask() {
    const stored = readStoredTask();
    if (!stored) return;
    if (stored.sample_id && state.samples.some((item) => item.sample_id === stored.sample_id)) {
      const sampleSelect = byId('sample-select');
      if (sampleSelect) sampleSelect.value = stored.sample_id;
      setSample(stored.sample_id);
    }
    state.taskId = stored.task_id;
    state.taskSampleId = stored.sample_id || (state.currentSample && state.currentSample.sample_id) || null;
    try {
      const response = await fetch(API_BASE + '/tasks/' + encodeURIComponent(stored.task_id), { cache: 'no-store' });
      const task = await readJsonResponse(response);
      if (state.taskId !== stored.task_id) return;
      renderTaskStatus(task);
      if (task.status === 'queued' || task.status === 'running') {
        setTaskActive(true);
        schedulePoll(POLL_INTERVAL_MS);
      } else {
        setTaskActive(false);
      }
    } catch (error) {
      if (state.taskId !== stored.task_id) return;
      clearStoredTask();
      state.taskId = null;
      state.taskSampleId = null;
      if (error.httpStatus !== 404) {
        showTaskError('恢复上次任务失败：' + error.message);
        setBadge(byId('task-status-badge'), '恢复失败', 'failed');
      }
      setTaskActive(false);
    }
  }

  async function init() {
    clearGlobalError();
    const select = byId('sample-select');
    const submit = byId('submit-task');
    if (select) {
      select.addEventListener('change', (event) => {
        if (!state.taskActive) {
          if (state.resultsTaskId) resetResults();
          setSample(event.target.value);
        }
      });
    }
    if (submit) submit.addEventListener('click', submitTask);
    const reloadResults = byId('reload-results');
    if (reloadResults) reloadResults.addEventListener('click', () => {
      if (state.taskId) loadResults(state.taskId);
    });
    const opacity = byId('overlay-opacity');
    if (opacity) opacity.addEventListener('input', (event) => {
      const value = Math.max(0, Math.min(100, Number(event.target.value) || 0));
      const canvas = byId('mask-overlay-canvas');
      if (canvas) canvas.style.opacity = String(value / 100);
      setText('overlay-opacity-value', value + '%');
    });
    const rgbToggle = byId('overlay-rgb-toggle');
    if (rgbToggle) rgbToggle.addEventListener('change', (event) => {
      const frame = byId('mask-preview-frame');
      if (frame) frame.classList.toggle('hide-rgb', !event.target.checked);
    });
    await loadHealth();
    await loadSamples();
    await resumeSavedTask();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();