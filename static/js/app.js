(() => {
  'use strict';

  const API_BASE = '/api/v1';
  const ASSET_BASE = '/assets/sample-previews';
  const POLL_INTERVAL_MS = 800;
  const MAX_POLL_FAILURES = 3;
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
      if (status === 'succeeded') showResultNote();
      else hideResultNote();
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
    state.pollFailures = 0;
    clearGlobalError();
    hideTaskError();
    hideResultNote();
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

  async function init() {
    clearGlobalError();
    const select = byId('sample-select');
    const submit = byId('submit-task');
    if (select) {
      select.addEventListener('change', (event) => {
        if (!state.taskActive) setSample(event.target.value);
      });
    }
    if (submit) submit.addEventListener('click', submitTask);
    await loadHealth();
    await loadSamples();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();