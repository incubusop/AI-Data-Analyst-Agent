/* API Client — centralized HTTP communication */
const API = {
  BASE: '/api',

  async request(method, path, body = null, isFormData = false) {
    const opts = { method, headers: {} };
    if (body && !isFormData) {
      opts.headers['Content-Type'] = 'application/json';
      opts.body = JSON.stringify(body);
    } else if (body && isFormData) {
      opts.body = body;
    }
    const res = await fetch(`${this.BASE}${path}`, opts);
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || err.error || `HTTP ${res.status}`);
    }
    return res.json();
  },

  health() { return this.request('GET', '/health'); },
  upload(formData) { return this.request('POST', '/upload', formData, true); },
  analyze(analysis_id) { return this.request('POST', '/analyze', { analysis_id }); },
  status(id) { return this.request('GET', `/analyze/${id}/status`); },
  results(id) { return this.request('GET', `/analyze/${id}`); },
  charts(id) { return this.request('GET', `/charts/${id}`); },
  report(id) { return this.request('GET', `/report/${id}`); },
  chat(analysis_id, message) { return this.request('POST', '/chat', { analysis_id, message }); },
};
