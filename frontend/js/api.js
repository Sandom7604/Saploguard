/* Browser-side API client. Credentials live in sessionStorage, never in the deployed bundle. */
const PGApi = (() => {
  const URL_KEY = 'pg_api_url';
  const TOKEN_KEY = 'pg_api_token';
  const base = () => (sessionStorage.getItem(URL_KEY) || window.SAPLOGUARD_CONFIG?.API_BASE_URL || '').replace(/\/$/, '');
  const token = () => sessionStorage.getItem(TOKEN_KEY) || '';
  const connected = () => Boolean(base());
  const authorized = () => Boolean(base() && token());

  async function request(path, options = {}, requiresAuth = false) {
    if (!connected()) throw new Error('Connect your local SAPLOGUARD backend in Settings first.');
    if (requiresAuth && !token()) throw new Error('This action needs the operator access token. Add it in Settings.');
    const headers = new Headers(options.headers || {});
    headers.set('bypass-tunnel-reminder', 'true');
    if (token()) headers.set('Authorization', `Bearer ${token()}`);
    if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
    let response;
    try {
      response = await fetch(`${base()}${path}`, { ...options, headers, mode: 'cors', cache: 'no-store' });
    } catch (error) {
      throw new Error(`Could not reach the local backend. Check the tunnel, URL and CORS settings. (${error.message})`);
    }
    let data = {};
    try { data = await response.json(); } catch (_) { /* handled below */ }
    if (!response.ok) throw new Error(data.detail || data.message || `Backend returned HTTP ${response.status}.`);
    return data;
  }
  function upload(path, fields, requiresAuth = false) {
    const body = new FormData();
    Object.entries(fields).forEach(([key, value]) => body.append(key, value));
    return request(path, { method: 'POST', body }, requiresAuth);
  }
  function setConnection(url, accessToken) {
    sessionStorage.setItem(URL_KEY, url.trim().replace(/\/$/, ''));
    if (accessToken.trim()) sessionStorage.setItem(TOKEN_KEY, accessToken.trim()); else sessionStorage.removeItem(TOKEN_KEY);
  }
  function clearConnection() { sessionStorage.removeItem(URL_KEY); sessionStorage.removeItem(TOKEN_KEY); }
  return {
    base, token, connected, authorized, setConnection, clearConnection, request, upload,
    health: () => fetch(`${base()}/api/health`, { cache: 'no-store' }).then(r => { if (!r.ok) throw new Error('Health check failed'); return r.json(); }),
    status: () => request('/api/status'),
    readings: (limit = 300) => request(`/api/readings?limit=${limit}`),
    profiles: () => request('/api/profiles'),
    createProfile: data => request('/api/profiles', { method: 'POST', body: JSON.stringify(data) }, true),
    updateProfile: (id, data) => request(`/api/profiles/${id}`, { method: 'PUT', body: JSON.stringify(data) }, true),
    overview: (id, weather) => { const q = new URLSearchParams(); if (id) q.set('plant_id', id); if (weather?.temperature_c != null) q.set('temperature', weather.temperature_c); if (weather?.humidity_percent != null) q.set('humidity', weather.humidity_percent); return request(`/api/overview${q.size ? `?${q}` : ''}`); },
    weather: () => request('/api/weather'),
    assistant: data => request('/api/assistant', { method: 'POST', body: JSON.stringify(data) }, true),
    identify: file => upload('/api/identify', { image: file }, true),
    detectProfile: file => upload('/api/profile-detect', { image: file }, true),
    scan: (id, file) => upload(`/api/phytocare/scan?plant_id=${id}`, { image: file }, true),
    compare: (id, before, after) => upload(`/api/phytocare/compare?plant_id=${id}`, { before, after }, true),
    rescue: id => request('/api/phytocare/rescue', { method: 'POST', body: JSON.stringify({ plant_id: Number(id) }) }, true),
    history: id => request(`/api/phytocare/history?plant_id=${id}`),
    careEvents: id => request(`/api/care-events?plant_id=${id}`),
    addCareEvent: data => request('/api/care-events', { method: 'POST', body: JSON.stringify(data) }, true),
    hardware: () => request('/api/hardware'),
    command: data => request('/api/hardware/command', { method: 'POST', body: JSON.stringify(data) }, true),
    anomalies: () => request('/api/anomalies'),
    incidentReplay: (id, limit = 500) => request(`/api/incident-replay?limit=${limit}${id ? `&plant_id=${encodeURIComponent(id)}` : ''}`),
    changeSummary: id => request('/api/change-summary', { method: 'POST', body: JSON.stringify({ plant_id: Number(id || 0) }) }, true),
    passport: (id, weather) => { const q = new URLSearchParams(); if (weather?.temperature_c != null) q.set('temperature', weather.temperature_c); if (weather?.humidity_percent != null) q.set('humidity', weather.humidity_percent); return request(`/api/passport/${id}${q.size ? `?${q}` : ''}`); }
  };
})();
