import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';

function parseArgs(argv) {
  const result = {};
  for (let index = 2; index < argv.length; index += 1) {
    const item = argv[index];
    if (!item.startsWith('--')) continue;
    const key = item.slice(2);
    const next = argv[index + 1];
    if (!next || next.startsWith('--')) result[key] = true;
    else {
      result[key] = next;
      index += 1;
    }
  }
  return result;
}

const args = parseArgs(process.argv);
const BASE_URL = String(args['base-url'] || process.env.SMOKE_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '');
const CDP_ROOT = String(args['cdp-url'] || process.env.CDP_ROOT || 'http://127.0.0.1:9223').replace(/\/$/, '');
const RUNS = Number(args.runs || 10);
const OUTPUT = String(args.output || 'outputs/m5_eval/stability_results.json');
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
  if (!values.length) return { min_ms: 0, p50_ms: 0, p95_ms: 0, max_ms: 0, mean_ms: 0 };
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
const externalRequests = [];
let currentMode = 'init';
let currentRun = 0;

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
    exceptions.push(currentMode + ' run ' + currentRun + ': ' + (message.params.exceptionDetails.text || 'Runtime exception'));
  }
  if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') {
    consoleErrors.push(currentMode + ' run ' + currentRun + ': ' + message.params.args.map((arg) => arg.value || arg.description || '').join(' '));
  }
  if (message.method === 'Network.requestWillBeSent') {
    const url = String(message.params.request && message.params.request.url || '');
    const isLocal = url.startsWith(BASE_URL);
    const isData = url.startsWith('data:') || url.startsWith('blob:') || url.startsWith('chrome');
    if (url && !isLocal && !isData) {
      externalRequests.push({ mode: currentMode, run: currentRun, url });
    }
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
    currentMode + ' run ' + currentRun + ' page ready'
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
    currentMode + ' run ' + currentRun + ' results ready'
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

const seenTaskIds = new Set();
const resultsByMode = { template: [], mock: [] };
const allRuns = [];

for (const mode of ['template', 'mock']) {
  currentMode = mode;
  for (let run = 1; run <= RUNS; run += 1) {
    currentRun = run;
    await send('Storage.clearDataForOrigin', { origin: BASE_URL, storageTypes: 'all' });
    await send('Network.clearBrowserCache');
    await send('Page.navigate', { url: BASE_URL + '/?m5_stability=' + mode + '_' + run });
    await waitForPageReady();

    const pageReadyMs = await evaluate('performance.now()');
    await evaluate(`(() => {
      const modeNode = document.getElementById('report-mode');
      modeNode.value = ${JSON.stringify(mode)};
      modeNode.dispatchEvent(new Event('change', { bubbles: true }));
      window.__m5StabilityStart = performance.now();
      document.getElementById('submit-task').click();
      return true;
    })()`);

    await waitForResults();
    const details = await evaluate(`(() => {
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
      return {
        taskId,
        taskStatus: document.getElementById('task-status-badge').textContent,
        reportMode: document.getElementById('report-mode-badge').textContent,
        tableRows: document.querySelectorAll('#area-table-body tr').length,
        chartBars: document.querySelectorAll('#area-chart .bar-column').length,
        maskHasPixels: document.getElementById('mask-preview-frame').classList.contains('has-mask'),
        maskDistinctColorsSampled: colors.size,
        reportHasLimitation: reportText.includes('inferred_reference_only'),
        downloadsReady,
        resultPanelVisible: !document.getElementById('results-content').classList.contains('hidden'),
        submitToResultsMs: performance.now() - window.__m5StabilityStart,
        totalE2eMs: performance.now(),
      };
    })()`);

    const expectedModeText = '生成模式：' + mode;
    const unique = !seenTaskIds.has(details.taskId);
    seenTaskIds.add(details.taskId);
    const passed = Boolean(
      details.taskId
      && unique
      && details.taskStatus === '已完成'
      && details.reportMode === expectedModeText
      && details.tableRows >= 4
      && details.chartBars >= 3
      && details.maskHasPixels
      && details.maskDistinctColorsSampled >= 3
      && details.reportHasLimitation
      && details.downloadsReady
      && details.resultPanelVisible
    );
    const item = {
      mode,
      run,
      passed,
      taskId: details.taskId,
      taskStatus: details.taskStatus,
      reportMode: details.reportMode,
      tableRows: details.tableRows,
      chartBars: details.chartBars,
      maskHasPixels: details.maskHasPixels,
      maskDistinctColorsSampled: details.maskDistinctColorsSampled,
      reportHasLimitation: details.reportHasLimitation,
      downloadsReady: details.downloadsReady,
      pageReadyMs: Number(pageReadyMs.toFixed(3)),
      submitToResultsMs: Number(details.submitToResultsMs.toFixed(3)),
      totalE2eMs: Number(details.totalE2eMs.toFixed(3)),
      uniqueTaskId: unique,
    };
    resultsByMode[mode].push(item);
    allRuns.push(item);
  }
}

function modeSummary(items) {
  const passed = items.filter((item) => item.passed).length;
  return {
    total: items.length,
    passed,
    failed: items.length - passed,
    all_passed: passed === items.length,
    total_e2e_ms: summarize(items.map((item) => item.totalE2eMs)),
    submit_to_results_ms: summarize(items.map((item) => item.submitToResultsMs)),
    page_ready_ms: summarize(items.map((item) => item.pageReadyMs)),
  };
}

const templateSummary = modeSummary(resultsByMode.template);
const mockSummary = modeSummary(resultsByMode.mock);
const uniqueTaskIds = seenTaskIds.size === allRuns.length;
const externalRequestCount = externalRequests.length;
const passedOverall = templateSummary.passed >= 9
  && mockSummary.passed === RUNS
  && uniqueTaskIds
  && externalRequestCount === 0
  && exceptions.length === 0
  && consoleErrors.length === 0;

const payload = {
  task: 'M5-02 offline Mock stability and consecutive full-flow verification',
  baseUrl: BASE_URL,
  runs_per_mode: RUNS,
  browser: 'Chrome headless via CDP',
  viewport: { width: 1440, height: 1000 },
  modes: ['template', 'mock'],
  template: templateSummary,
  mock: mockSummary,
  passed_overall: passedOverall,
  unique_task_ids: uniqueTaskIds,
  task_count: allRuns.length,
  external_requests: externalRequests,
  exceptions,
  consoleErrors,
  runs: allRuns,
  method: {
    template_flow: '10 consecutive full browser flows using deterministic template report (no LLM call)',
    mock_flow: '10 consecutive full browser flows using offline mock report mode',
    isolation: 'browser cache and same-origin storage cleared before every run; fresh navigations with unique query string',
    mock_offline_check: 'Network.requestWillBeSent monitors all requests; no non-local network requests allowed',
  },
};
mkdirSync(dirname(OUTPUT), { recursive: true });
writeFileSync(OUTPUT, JSON.stringify(payload, null, 2) + '\n', 'utf8');

console.log(JSON.stringify({
  template: templateSummary,
  mock: mockSummary,
  passed_overall: passedOverall,
  unique_task_ids: uniqueTaskIds,
  task_count: allRuns.length,
  external_request_count: externalRequestCount,
  exceptions: exceptions.length,
  consoleErrors: consoleErrors.length,
  output: OUTPUT,
}, null, 2));

ws.close();
if (!passedOverall) process.exitCode = 1;