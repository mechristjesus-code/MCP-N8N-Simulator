(() => {
  'use strict';
  const TYPES = ['trigger','set','if','switch','merge','collect','filter','split','http_mock','mcp_tool','fail','noop'];
  const STORAGE_KEY = 'mcp-n8n-simulator.workflow-editor.v1';
  const $ = (id) => document.getElementById(id);
  const state = {
    id: 'workflow-local',
    name: 'New workflow',
    schema_version: '1.0',
    start: '',
    nodes: [],
    connections: {},
    ui: { nodes: {} },
    metadata: { editor: 'offline-mobile-editor', editor_version: 1 }
  };
  let selected = [];
  let drag = null;
  let nextId = 1;

  function status(message, kind = '') {
    $('status').textContent = message;
    $('status').dataset.kind = kind;
  }
  function safeObject(value) {
    return value !== null && typeof value === 'object' && !Array.isArray(value);
  }
  function uniqueId() {
    let id;
    do { id = 'node-' + nextId++; } while (state.nodes.some((node) => node.id === id));
    return id;
  }
  function positionFor(index) {
    return { x: 36 + (index % 4) * 235, y: 34 + Math.floor(index / 4) * 150 };
  }
  function addNode(type) {
    if (!TYPES.includes(type)) return;
    const id = uniqueId();
    const node = { id, name: type.replaceAll('_', ' '), type, params: {} };
    state.nodes.push(node);
    state.ui.nodes[id] = positionFor(state.nodes.length - 1);
    if (!state.start) state.start = id;
    selected = [id];
    render();
    status('Added ' + type + ' node.');
  }
  function normalizeDocument(document) {
    if (!safeObject(document) || document.schema_version !== '1.0' || !Array.isArray(document.nodes) || !safeObject(document.connections)) {
      throw new Error('Expected a canonical workflow v1 document.');
    }
    if (document.nodes.length > 1000) throw new Error('Workflow exceeds the 1,000-node editor limit.');
    const normalized = {
      id: typeof document.id === 'string' ? document.id : 'imported-workflow',
      name: typeof document.name === 'string' ? document.name : 'Imported workflow',
      schema_version: '1.0',
      start: typeof document.start === 'string' ? document.start : '',
      nodes: document.nodes.map((node) => {
        if (!safeObject(node) || typeof node.id !== 'string' || !TYPES.includes(node.type) || !safeObject(node.params)) {
          throw new Error('Import contains an invalid or unsupported node.');
        }
        const clean = { id: node.id, name: typeof node.name === 'string' ? node.name : node.id, type: node.type, params: node.params };
        if (node.retry !== undefined) clean.retry = node.retry;
        return clean;
      }),
      connections: document.connections,
      ui: safeObject(document.ui) && safeObject(document.ui.nodes) ? { nodes: document.ui.nodes } : { nodes: {} },
      metadata: safeObject(document.metadata) ? document.metadata : {}
    };
    for (const node of normalized.nodes) {
      const position = normalized.ui.nodes[node.id];
      if (!safeObject(position) || !Number.isFinite(position.x) || !Number.isFinite(position.y)) {
        normalized.ui.nodes[node.id] = positionFor(normalized.nodes.indexOf(node));
      } else {
        normalized.ui.nodes[node.id] = {
          x: Math.max(8, Math.min(1180, position.x)),
          y: Math.max(8, Math.min(880, position.y))
        };
      }
    }
    nextId = normalized.nodes.reduce((max, node) => {
      const match = /^node-(\d+)$/.exec(node.id);
      return match ? Math.max(max, Number(match[1]) + 1) : max;
    }, 1);
    return normalized;
  }
  function snapshot() {
    return JSON.parse(JSON.stringify(state));
  }
  function replaceState(document) {
    const normalized = normalizeDocument(document);
    for (const key of Object.keys(state)) delete state[key];
    Object.assign(state, normalized);
    selected = [];
    $('workflow-name').value = state.name;
    render();
  }
  function saveLocal() {
    try {
      state.name = $('workflow-name').value.trim() || 'Untitled workflow';
      localStorage.setItem(STORAGE_KEY, JSON.stringify(snapshot()));
      status('Saved in this browser on this device.', 'good');
    } catch (error) {
      status('Local save unavailable: ' + error.message, 'error');
    }
  }
  function validate() {
    const errors = [];
    const ids = new Set();
    if (state.schema_version !== '1.0') errors.push('schema_version must be 1.0');
    if (!state.nodes.length) errors.push('workflow needs at least one node');
    for (const node of state.nodes) {
      if (!node.id || ids.has(node.id)) errors.push('node IDs must be unique and non-empty');
      ids.add(node.id);
      if (!TYPES.includes(node.type)) errors.push('unsupported node type: ' + node.type);
      if (!safeObject(node.params)) errors.push('node params must be an object: ' + node.id);
    }
    if (!ids.has(state.start)) errors.push('start must identify an existing node');
    for (const [source, edges] of Object.entries(state.connections)) {
      if (!ids.has(source)) errors.push('unknown connection source: ' + source);
      if (!Array.isArray(edges)) { errors.push('connections must be arrays: ' + source); continue; }
      for (const edge of edges) {
        if (!safeObject(edge) || !ids.has(edge.to)) errors.push('connection has an unknown destination from ' + source);
      }
    }
    const visiting = new Set();
    const visited = new Set();
    function visit(id) {
      if (visiting.has(id)) { errors.push('cycle detected at node: ' + id); return; }
      if (visited.has(id)) return;
      visiting.add(id);
      for (const edge of state.connections[id] || []) if (edge && ids.has(edge.to)) visit(edge.to);
      visiting.delete(id);
      visited.add(id);
    }
    for (const id of ids) visit(id);
    return { valid: errors.length === 0, errors };
  }
  function drawEdges() {
    const svg = $('edges');
    svg.querySelectorAll('line.edge, text.edge-label').forEach((item) => item.remove());
    for (const [source, edges] of Object.entries(state.connections)) {
      const from = state.ui.nodes[source];
      if (!from || !Array.isArray(edges)) continue;
      for (const edge of edges) {
        if (!safeObject(edge) || typeof edge.to !== 'string') continue;
        const to = state.ui.nodes[edge.to];
        if (!to) continue;
        const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
        line.setAttribute('class', 'edge');
        line.setAttribute('x1', String(from.x + 190));
        line.setAttribute('y1', String(from.y + 43));
        line.setAttribute('x2', String(to.x));
        line.setAttribute('y2', String(to.y + 43));
        svg.appendChild(line);
        if (edge.branch) {
          const label = document.createElementNS('http://www.w3.org/2000/svg', 'text');
          label.setAttribute('class', 'edge-label');
          label.setAttribute('x', String((from.x + 190 + to.x) / 2));
          label.setAttribute('y', String((from.y + to.y) / 2 + 35));
          label.textContent = edge.branch;
          svg.appendChild(label);
        }
      }
    }
  }
  function renderInspector() {
    const node = state.nodes.find((item) => item.id === selected[0]);
    $('inspector-empty').hidden = Boolean(node);
    $('inspector-fields').hidden = !node;
    if (!node) return;
    $('node-name').value = node.name;
    $('node-params').value = JSON.stringify(node.params, null, 2);
    $('node-inspector-status').textContent = selected.length > 1 ? 'Two nodes selected. Connect them from the toolbar.' : 'Editing ' + node.id;
  }
  function render() {
    const layer = $('node-layer');
    layer.replaceChildren();
    state.nodes.forEach((node) => {
      const position = state.ui.nodes[node.id] || positionFor(state.nodes.indexOf(node));
      state.ui.nodes[node.id] = position;
      const card = document.createElement('article');
      card.className = 'node-card' + (selected.includes(node.id) ? ' selected' : '') + (state.start === node.id ? ' start-node' : '');
      card.style.left = position.x + 'px';
      card.style.top = position.y + 'px';
      card.dataset.id = node.id;
      const head = document.createElement('div');
      head.className = 'node-head';
      const type = document.createElement('span');
      type.className = 'node-type';
      type.textContent = node.type;
      const marker = document.createElement('span');
      marker.className = 'node-start';
      marker.textContent = state.start === node.id ? 'START' : '';
      head.append(type, marker);
      const title = document.createElement('div');
      title.className = 'node-title';
      title.textContent = node.name || node.id;
      card.append(head, title);
      card.addEventListener('click', () => {
        if (selected.includes(node.id)) selected = selected.filter((id) => id !== node.id);
        else selected = selected.length === 1 ? [...selected, node.id] : [node.id];
        render();
      });
      card.addEventListener('pointerdown', (event) => {
        if (event.target.closest('button')) return;
        drag = { id: node.id, x: event.clientX, y: event.clientY, origin: { ...position } };
        card.setPointerCapture(event.pointerId);
      });
      card.addEventListener('pointermove', (event) => {
        if (!drag || drag.id !== node.id) return;
        const next = {
          x: Math.max(8, Math.min(1180, drag.origin.x + event.clientX - drag.x)),
          y: Math.max(8, Math.min(880, drag.origin.y + event.clientY - drag.y))
        };
        state.ui.nodes[node.id] = next;
        card.style.left = next.x + 'px';
        card.style.top = next.y + 'px';
        drawEdges();
      });
      card.addEventListener('pointerup', () => { drag = null; });
      card.addEventListener('pointercancel', () => { drag = null; });
      layer.appendChild(card);
    });
    $('node-count').textContent = state.nodes.length + ' nodes';
    renderInspector();
    drawEdges();
  }
  function connectSelected() {
    if (selected.length !== 2) { status('Select exactly two nodes: source first, destination second.', 'error'); return; }
    const [source, target] = selected;
    if (source === target) { status('A node cannot connect to itself.', 'error'); return; }
    const edges = state.connections[source] || (state.connections[source] = []);
    if (edges.some((edge) => edge.to === target)) { status('Those nodes are already connected.', 'error'); return; }
    const branch = $('branch-label').value;
    edges.push(branch ? { to: target, branch } : { to: target });
    selected = [source];
    render();
    status('Connection added. Validate the workflow before export.');
  }
  function deleteSelected() {
    const id = selected[0];
    if (!id) return;
    state.nodes = state.nodes.filter((node) => node.id !== id);
    delete state.connections[id];
    for (const edges of Object.values(state.connections)) {
      if (Array.isArray(edges)) {
        for (let i = edges.length - 1; i >= 0; i -= 1) if (edges[i].to === id) edges.splice(i, 1);
      }
    }
    if (state.start === id) state.start = state.nodes[0]?.id || '';
    delete state.ui.nodes[id];
    selected = [];
    render();
    status('Node removed from the in-memory workflow.');
  }
  function exportJson() {
    state.name = $('workflow-name').value.trim() || 'Untitled workflow';
    const report = validate();
    if (!report.valid) { status('Export blocked: ' + report.errors.join('; '), 'error'); return; }
    const blob = new Blob([JSON.stringify(snapshot(), null, 2) + '\n'], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = (state.id || 'workflow') + '.json';
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    status('Canonical workflow JSON exported.', 'good');
  }
  function importJson(file) {
    if (!file) return;
    if (file.size > 1024 * 1024) { status('Import rejected: file exceeds 1 MiB.', 'error'); return; }
    const reader = new FileReader();
    reader.onload = () => {
      try {
        replaceState(JSON.parse(String(reader.result)));
        $('workflow-name').value = state.name;
        status('Workflow imported. Validate before exporting or simulating.', 'good');
      } catch (error) { status('Import rejected: ' + error.message, 'error'); }
    };
    reader.onerror = () => status('Could not read the selected file.', 'error');
    reader.readAsText(file);
  }
  $('add-node').addEventListener('click', () => addNode($('node-type').value));
  $('connect-nodes').addEventListener('click', connectSelected);
  async function callEngine(path, payload) {
    const response = await fetch(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
      credentials: 'same-origin',
      cache: 'no-store'
    });
    const result = await response.json();
    if (!response.ok) {
      showRuntimeResult(result);
      const detail = Array.isArray(result.errors) ? result.errors.join('; ') : (result.error || result.status || 'Request failed');
      throw new Error(detail);
    }
    return result;
  }
  function showRuntimeResult(result) {
    const panel = $('runtime-result');
    panel.hidden = false;
    panel.textContent = JSON.stringify(result, null, 2);
  }
  async function loadHistory(quiet = false) {
    const button = $('refresh-history');
    if (button) button.disabled = true;
    if (!quiet) status('Loading recent local simulation history…');
    try {
      const response = await fetch('/api/history?limit=20', {
        method: 'GET',
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'Accept': 'application/json' }
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || 'History request failed');
      const panel = $('history-panel');
      const list = $('history-list');
      list.replaceChildren();
      panel.hidden = false;
      if (!payload.runs.length) {
        const empty = document.createElement('p');
        empty.className = 'muted';
        empty.textContent = 'No local simulation runs have been recorded yet.';
        list.append(empty);
      }
      for (const run of payload.runs) {
        const card = document.createElement('article');
        card.className = 'history-run';
        const heading = document.createElement('div');
        heading.className = 'history-run-heading';
        const title = document.createElement('strong');
        title.textContent = (run.status || 'unknown').toUpperCase() + ' · ' + String(run.run_id || 'run').slice(0, 8);
        const meta = document.createElement('span');
        meta.textContent = String(run.steps || 0) + ' steps · ' + String(run.mode || 'simulation');
        heading.append(title, meta);
        const trace = document.createElement('ol');
        trace.className = 'history-trace';
        for (const item of (Array.isArray(run.trace) ? run.trace : [])) {
          const entry = document.createElement('li');
          const node = document.createElement('code');
          node.textContent = String(item.node || 'unknown node');
          const stateLabel = document.createElement('span');
          stateLabel.textContent = String(item.state || 'unknown') +
            (Number.isInteger(item.attempts) ? ' · attempts ' + item.attempts : '');
          entry.append(node, stateLabel);
          trace.append(entry);
        }
        card.append(heading, trace);
        if (run.trace_truncated) {
          const note = document.createElement('p');
          note.className = 'muted';
          note.textContent = 'Trace shortened to the first 100 node events.';
          card.append(note);
        }
        list.append(card);
      }
      if (!quiet) status('Loaded ' + payload.count + ' recent local simulation run(s).', 'good');
    } catch (error) {
      if (!quiet) status('Could not load execution history: ' + error.message, 'error');
    } finally {
      if (button) button.disabled = false;
    }
  }
  $('refresh-history').addEventListener('click', () => loadHistory());
  $('close-history').addEventListener('click', () => { $('history-panel').hidden = true; });
  $('validate-workflow').addEventListener('click', async () => {
    state.name = $('workflow-name').value.trim() || 'Untitled workflow';
    const button = $('validate-workflow');
    button.disabled = true;
    status('Running authoritative engine validation on this device…');
    try {
      const result = await callEngine('/api/validate', { workflow: snapshot() });
      showRuntimeResult(result);
      status(result.valid ? 'Engine validation passed.' : 'Engine validation reported errors.', result.valid ? 'good' : 'error');
    } catch (error) {
      status('Engine validation failed: ' + error.message, 'error');
    } finally {
      button.disabled = false;
    }
  });
  $('simulate-workflow').addEventListener('click', async () => {
    state.name = $('workflow-name').value.trim() || 'Untitled workflow';
    const button = $('simulate-workflow');
    button.disabled = true;
    status('Running offline simulation. No live MCP or network actions are available…');
    try {
      const result = await callEngine('/api/simulate', { workflow: snapshot(), max_steps: 500 });
      showRuntimeResult(result);
      const completed = result.status === 'completed';
      status(completed ? 'Offline simulation completed.' : 'Simulation did not complete: ' + (result.error || result.status), completed ? 'good' : 'error');
      await loadHistory(true);
    } catch (error) {
      status('Offline simulation refused: ' + error.message, 'error');
    } finally {
      button.disabled = false;
    }
  });
  $('save-workflow').addEventListener('click', saveLocal);
  $('export-workflow').addEventListener('click', exportJson);
  $('import-file').addEventListener('change', (event) => importJson(event.target.files?.[0]));
  $('new-workflow').addEventListener('click', () => {
    const fresh = { id: 'workflow-local-' + Date.now(), name: 'New workflow', schema_version: '1.0', start: '', nodes: [], connections: {}, ui: { nodes: {} }, metadata: { editor: 'offline-mobile-editor', editor_version: 1 } };
    replaceState(fresh);
    addNode('trigger');
    status('New workflow created.');
  });
  $('workflow-name').addEventListener('input', () => { state.name = $('workflow-name').value; });
  $('node-name').addEventListener('input', () => {
    const node = state.nodes.find((item) => item.id === selected[0]);
    if (node) { node.name = $('node-name').value; render(); }
  });
  $('node-params').addEventListener('change', () => {
    const node = state.nodes.find((item) => item.id === selected[0]);
    if (!node) return;
    try {
      const parsed = JSON.parse($('node-params').value);
      if (!safeObject(parsed)) throw new Error('parameters must be a JSON object');
      node.params = parsed;
      $('node-inspector-status').textContent = 'Parameters updated.';
    } catch (error) { $('node-inspector-status').textContent = error.message; }
  });
  $('set-start').addEventListener('click', () => {
    if (!selected[0]) return;
    state.start = selected[0];
    render();
    status('Start node updated.');
  });
  $('delete-node').addEventListener('click', deleteSelected);

  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) replaceState(JSON.parse(saved));
    else { addNode('trigger'); status('New local workflow ready.'); }
  } catch (error) {
    addNode('trigger');
    status('Browser storage unavailable; workflow is in memory only. ' + error.message, 'error');
  }
})();
