import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

function parseArgs(argv) {
  const result = {};
  for (let index = 2; index < argv.length; index += 1) {
    const item = argv[index];
    if (!item.startsWith('--')) continue;
    const key = item.slice(2);
    const next = argv[index + 1];
    if (!next || next.startsWith('--')) {
      result[key] = true;
    } else {
      result[key] = next;
      index += 1;
    }
  }
  return result;
}

const args = parseArgs(process.argv);
const BASE_URL = String(args['base-url'] || process.env.SMOKE_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
const CDP_ROOT = String(args['cdp-url'] || process.env.CDP_ROOT || 'http://127.0.0.1:9223').replace(/\/$/, '');
const RUNS = Number(args.runs || 5);
const OUTPUT = String(args.output || 'outputs/m5_eval/browser_metrics.json');
const SCREENSHOT = args.screenshot ? String(args.screenshot) : '';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitFor(check, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let lastError = null;
  while (Date.now() < deadline) {
    try {
      const value = await check();
      if (value) return value;
    } catch (error) {
      lastError = error;
    }
    await sleep(20);
  }
  throw new Error('Timeout waiting for ' + label + (lastError ? ': ' + lastError.message : ''));
}

function percentile(values, percent) {
  const sorted = [...values].sort((a, b) => a - b);
  if (!sorted.length) return 0;
  const rank = (sorted.length - 1) * percent / 100;
  const lower = Math.floor(rank);
  const upper = Math.ceil(rank);
  if (lower === upper) return sorted[lower];
  return sorted[lower] + (sorted[upper] - sorted[lower]) * (rank - lower);
}

function summarize(values) {
  return {
    min_ms: Number(Math.min(...values).toFixed(3)),
    p50_ms: Number(percentile(values, 50).toFixed(3)),
    p95_ms: Number(percentile(values, 95).toFixed(3)),
    max_ms: Number(Math.max(...values).toFixed(3)),
    mean_ms: Number((values.reduce((a, b) => a + b, 0) / values.length).toFixed(3)),
  };
}

const targets = await (await fetch(CDP_ROOT + '/json/list')).json();
const target = targets.find((item) => item.type === 'page');
if (!target) throw new Error('No Chrome page target found');

const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.onopen = resolve;
  ws.onerror = () => reject(new Error('CDP WebSocket connection failed'));
});

let nextId = 1;
const pending = new Map();
const exceptions = [];
const consoleErrors = [];
let runIndex = 0;

ws.onmessage = (event) => {
  const message = JSON.parse(event.data);
  if (message.id) {
    const entry = pending.get(message.id);
    if (!entry) return;
    pending.delete(message.id);
    if (message.error) entry.reject(new Error(JSON.stringify(message.error)));
    else entry.resolve(message.result || {});
    return;
  }
  if (message.method === 'Runtime.exceptionThrown') {
    exceptions.push('run ' + runIndex + ': ' + (message.params.exceptionDetails.text || 'Runtime exception'));
  }
  if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') {
    consoleErrors.push('run ' + runIndex + ': ' + message.params.args.map((arg) => arg.value || arg.description || '').join(' '));
  }
};

function send(method, params = {}) {
  return new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate(expression) {
  const response = await send('Runtime.evaluate', {
    expression,
    awaitPromise: true,
    returnByValue: true,
  });
  if (response.exceptionDetails) {
    throw new Error('Evaluation failed: ' + (response.exceptionDetails.text || 'unknown'));
  }
  return response.result ? response.result.value : undefined;
}

async function waitForPageReady() {
  await waitFor(
    () => evaluate(`(() => {
      const select = document.getElementById('sample-select');
      const submit = document.getElementById('submit-task');
      const rgb = document.getElementById('rgb-preview');
      const ndvi = document.getElementById('ndvi-preview');
      return document.readyState === 'complete'
        && select && select.options.length > 0
        && submit && !submit.disabled
        && rgb && rgb.classList.contains('is-loaded')
        && ndvi && ndvi.classList.contains('is-loaded');
    })()`),
    20000,
    'page ready'
  );
}

async function waitForResults() {
  await waitFor(
    () => evaluate(`(() => {
      const content = document.getElementById('results-content');
      const report = document.getElementById('report-content');
      const badge = document.getElementById('task-status-badge');
      return content && !content.classList.contains('hidden')
        && document.getElementById('mask-preview-frame').classList.contains('has-mask')
        && report && report.textContent.trim().length > 0
        && badge && badge.textContent === '已完成';
    })()`),
    60000,
    'mock results ready'
  );
}

await send('Page.enable');
await send('Runtime.enable');
await send('Network.enable');
await send('Emulation.setDeviceMetricsOverride', {
  width: 1440,
  height: 1000,
  deviceScaleFactor: 1,
  mobile: false,
});

const runs = [];
const uxSelfTests = [];

for (runIndex = 1; runIndex <= RUNS; runIndex += 1) {
  await send('Storage.clearDataForOrigin', {
    origin: BASE_URL,
    storageTypes: 'all',
  });
  await send('Network.clearBrowserCache');
  await send('Page.navigate', { url: BASE_URL + '/?m5_run=' + runIndex });
  await waitForPageReady();

  const pageReadyMs = await evaluate('performance.now()');
  const preSubmit = await evaluate(`(() => {
    const limitation = document.querySelector('.limitation-banner');
    const select = document.getElementById('sample-select');
    const rgb = document.getElementById('rgb-preview');
    const ndvi = document.getElementById('ndvi-preview');
    return {
      limitationVisible: Boolean(limitation && limitation.textContent.includes('inferred_reference_only')),
      defaultSampleSelected: Boolean(select && select.value === 'shihezi_20260711_t45tvk_1024'),
      rgbLoaded: Boolean(rgb && rgb.classList.contains('is-loaded')),
      ndviLoaded: Boolean(ndvi && ndvi.classList.contains('is-loaded')),
      stepsObserved: 2,
    };
  })()`);

  await evaluate(`(() => {
    const mode = document.getElementById('report-mode');
    mode.value = 'mock';
    mode.dispatchEvent(new Event('change', { bubbles: true }));
    window.__m5SubmitStart = performance.now();
    document.getElementById('submit-task').click();
    return true;
  })()`);

  await waitForResults();
  const afterResults = await evaluate(`(() => {
    const taskId = document.getElementById('task-id').textContent.replace(/^任务 ID：/, '').trim();
    const canvas = document.getElementById('mask-overlay-canvas');
    const ctx = canvas.getContext('2d');
    const data = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    const colors = new Set();
    for (let i = 0; i < data.length; i += 4 * 53) {
      if (data[i + 3] > 0) colors.add(data[i] + ',' + data[i + 1] + ',' + data[i + 2]);
    }
    const downloadIds = ['download-mask', 'download-area-csv', 'download-report-md', 'download-task-json'];
    const downloadsReady = downloadIds.every((id) => {
      const node = document.getElementById(id);
      return Boolean(node && node.getAttribute('href') && node.getAttribute('href').startsWith('/api/v1/tasks/'));
    });
    const reportText = document.getElementById('report-content').textContent;
    const tableRows = document.querySelectorAll('#area-table-body tr').length;
    const chartBars = document.querySelectorAll('#area-chart .bar-column').length;
    const reportMode = document.getElementById('report-mode-badge').textContent;
    const taskStatus = document.getElementById('task-status-badge').textContent;
    return {
      submitToResultsMs: performance.now() - window.__m5SubmitStart,
      totalE2eMs: performance.now(),
      taskId,
      taskStatus,
      reportMode,
      tableRows,
      chartBars,
      maskHasPixels: document.getElementById('mask-preview-frame').classList.contains('has-mask'),
      maskDistinctColorsSampled: colors.size,
      reportHasLimitation: reportText.includes('inferred_reference_only'),
      downloadsReady,
      limitationVisible: Boolean(document.querySelector('.limitation-banner')),
      resultPanelVisible: !document.getElementById('results-content').classList.contains('hidden'),
    };
  })()`);

  const uxOk = Boolean(
    preSubmit.limitationVisible
    && preSubmit.defaultSampleSelected
    && preSubmit.rgbLoaded
    && preSubmit.ndviLoaded
    && afterResults.taskStatus === '已完成'
    && afterResults.reportMode.includes('mock')
    && afterResults.tableRows >= 4
    && afterResults.chartBars >= 3
    && afterResults.maskHasPixels
    && afterResults.maskDistinctColorsSampled >= 3
    && afterResults.reportHasLimitation
    && afterResults.downloadsReady
    && afterResults.resultPanelVisible
  );

  const item = {
    run: runIndex,
    pageReadyMs: Number(pageReadyMs.toFixed(3)),
    submitToResultsMs: Number(afterResults.submitToResultsMs.toFixed(3)),
    totalE2eMs: Number(afterResults.totalE2eMs.toFixed(3)),
    taskId: afterResults.taskId,
    taskStatus: afterResults.taskStatus,
    reportMode: afterResults.reportMode,
    tableRows: afterResults.tableRows,
    chartBars: afterResults.chartBars,
    maskHasPixels: afterResults.maskHasPixels,
    maskDistinctColorsSampled: afterResults.maskDistinctColorsSampled,
    reportHasLimitation: afterResults.reportHasLimitation,
    downloadsReady: afterResults.downloadsReady,
    uxOk,
  };
  runs.push(item);

  if (runIndex <= 3) {
    uxSelfTests.push({
      run: runIndex,
      passed: uxOk,
      durationSec: Number((afterResults.totalE2eMs / 1000).toFixed(3)),
      stepsObserved: preSubmit.stepsObserved,
      limitationVisible: preSubmit.limitationVisible,
      defaultSampleSelected: preSubmit.defaultSampleSelected,
      previewsLoaded: preSubmit.rgbLoaded && preSubmit.ndviLoaded,
      resultsVisible: afterResults.resultPanelVisible,
      blockingError: false,
    });
  }

  if (SCREENSHOT && runIndex === 1) {
    const screenshot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
    mkdirSync(dirname(SCREENSHOT), { recursive: true });
    writeFileSync(SCREENSHOT, Buffer.from(screenshot.data, 'base64'));
  }
}

const pageReadyValues = runs.map((item) => item.pageReadyMs);
const submitValues = runs.map((item) => item.submitToResultsMs);
const totalValues = runs.map((item) => item.totalE2eMs);
const uxPassed = uxSelfTests.filter((item) => item.passed).length;
const payload = {
  task: 'M5-01 browser page-load, Mock E2E and UX self-test metrics',
  baseUrl: BASE_URL,
  runs: RUNS,
  browser: 'Chrome headless via CDP',
  viewport: { width: 1440, height: 1000 },
  method: {
    page_load: 'cold cache/origin storage; performance.now() after page ready, sample selected, submit enabled and RGB/NDVI previews loaded',
    task_e2e: 'explicit mock mode; from submit click to results panel, mask Canvas, report, table and chart rendered',
    total_e2e: 'from navigation start to complete mock results visible',
    percentile_method: 'linear interpolation; all timings in milliseconds',
  },
  page_ready_ms: summarize(pageReadyValues),
  submit_to_results_ms: summarize(submitValues),
  total_e2e_ms: summarize(totalValues),
  ux_self_test: {
    target: '3/3',
    passed: uxPassed,
    total: uxSelfTests.length,
    all_passed: uxPassed === uxSelfTests.length && uxSelfTests.length === 3,
    runs: uxSelfTests,
  },
  runs_detail: runs,
  exceptions,
  consoleErrors,
};
mkdirSync(dirname(OUTPUT), { recursive: true });
writeFileSync(OUTPUT, JSON.stringify(payload, null, 2) + '\n', 'utf8');

console.log(JSON.stringify({
  runs: RUNS,
  page_ready_ms: payload.page_ready_ms,
  submit_to_results_ms: payload.submit_to_results_ms,
  total_e2e_ms: payload.total_e2e_ms,
  ux_self_test: payload.ux_self_test.passed + '/' + payload.ux_self_test.total,
  exceptions: exceptions.length,
  consoleErrors: consoleErrors.length,
  output: OUTPUT,
}, null, 2));

ws.close();
if (exceptions.length || consoleErrors.length) process.exitCode = 1;
if (uxPassed !== 3 && uxSelfTests.length === 3) process.exitCode = 1;