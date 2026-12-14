/* Browser API helper. Connection details stay in this browser tab. */
const PGApi = (() => {
  const URL_KEY = "pg_api_url";
  const TOKEN_KEY = "pg_api_token";

  function baseUrl() {
    const savedUrl = sessionStorage.getItem(URL_KEY);
    const configuredUrl = window.SAPLOGUARD_CONFIG?.API_BASE_URL || "";
    return (savedUrl || configuredUrl).replace(/\/$/, "");
  }

  function accessToken() {
    return sessionStorage.getItem(TOKEN_KEY) || "";
  }

  function isConnected() {
    return Boolean(baseUrl());
  }

  function hasOperatorAccess() {
    return Boolean(baseUrl() && accessToken());
  }

  async function send(path, options = {}, needsToken = false, wantsFile = false) {
    if (!isConnected()) {
      throw new Error("Connect your local SAPLOGUARD backend in Settings first.");
    }
    if (needsToken && !accessToken()) {
      throw new Error("Add the operator access token in Settings to do that.");
    }

    const headers = new Headers(options.headers || {});
    headers.set("bypass-tunnel-reminder", "true");
    if (accessToken()) {
      headers.set("Authorization", `Bearer ${accessToken()}`);
    }
    if (options.body && !(options.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }

    let response;
    try {
      response = await fetch(`${baseUrl()}${path}`, {
        ...options,
        headers,
        mode: "cors",
        cache: "no-store",
      });
    } catch (error) {
      throw new Error(`Could not reach the local backend. Check the URL and connection. (${error.message})`);
    }

    if (!response.ok) {
      let problem = {};
      try {
        problem = await response.json();
      } catch (_) {
        // Some errors do not include JSON details.
      }
      throw new Error(problem.detail || problem.message || `Backend returned HTTP ${response.status}.`);
    }

    if (wantsFile) {
      return response;
    }
    return response.json();
  }

  function postJson(path, data, needsToken = false) {
    return send(path, {
      method: "POST",
      body: JSON.stringify(data),
    }, needsToken);
  }

  function upload(path, files) {
    const body = new FormData();
    Object.entries(files).forEach(([name, file]) => body.append(name, file));
    return send(path, { method: "POST", body }, true);
  }

  function saveConnection(url, token) {
    sessionStorage.setItem(URL_KEY, url.trim().replace(/\/$/, ""));
    if (token.trim()) {
      sessionStorage.setItem(TOKEN_KEY, token.trim());
    } else {
      sessionStorage.removeItem(TOKEN_KEY);
    }
  }

  function clearConnection() {
    sessionStorage.removeItem(URL_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
  }

  function addWeatherToQuery(query, weather) {
    if (weather?.temperature_c != null) {
      query.set("temperature", weather.temperature_c);
    }
    if (weather?.humidity_percent != null) {
      query.set("humidity", weather.humidity_percent);
    }
  }

  return {
    base: baseUrl,
    token: accessToken,
    connected: isConnected,
    authorized: hasOperatorAccess,
    setConnection: saveConnection,
    clearConnection,

    async health() {
      const response = await fetch(`${baseUrl()}/api/health`, { cache: "no-store" });
      if (!response.ok) throw new Error("Health check failed");
      return response.json();
    },

    status() {
      return send("/api/status");
    },

    readings(limit = 300, plantId, afterId = 0) {
      const query = new URLSearchParams({ limit });
      if (plantId) query.set("plant_id", plantId);
      if (afterId > 0) query.set("after_id", afterId);
      return send(`/api/readings?${query}`);
    },

    setActiveProfile(plantId) {
      return postJson("/api/active-profile", { plant_id: plantId ? Number(plantId) : null }, true);
    },

    profiles() {
      return send("/api/profiles");
    },

    createProfile(profile) {
      return postJson("/api/profiles", profile, true);
    },

    updateProfile(plantId, profile) {
      return send(`/api/profiles/${plantId}`, {
        method: "PUT",
        body: JSON.stringify(profile),
      }, true);
    },

    overview(plantId, weather) {
      const query = new URLSearchParams();
      if (plantId) query.set("plant_id", plantId);
      addWeatherToQuery(query, weather);
      const suffix = query.size ? `?${query}` : "";
      return send(`/api/overview${suffix}`);
    },

    wateringPrediction(plantId, weather) {
      const query = new URLSearchParams();
      addWeatherToQuery(query, weather);
      const suffix = query.size ? `?${query}` : "";
      return send(`/api/profiles/${plantId}/watering-prediction${suffix}`);
    },

    applyWateringPrediction(plantId, threshold, decision = "accepted") {
      return postJson(`/api/profiles/${plantId}/watering-prediction/apply`, {
        threshold_percent: threshold,
        decision,
      }, true);
    },

    profileCsv(plantId) {
      return send(`/api/profiles/${plantId}/csv`);
    },

    selectProfileCsv(plantId, filename, confirmCross = false) {
      return postJson(`/api/profiles/${plantId}/csv/select`, {
        filename,
        confirm_cross_profile: confirmCross,
      }, true);
    },

    async downloadProfileCsv(plantId) {
      const response = await send(`/api/profiles/${plantId}/csv/download`, {}, false, true);
      const header = response.headers.get("Content-Disposition") || "";
      const match = header.match(/filename="?([^";]+)"?/);
      return {
        blob: await response.blob(),
        filename: match ? match[1] : `saploguard_p${plantId}.csv`,
      };
    },

    captureCropSnapshot(plantId, image, weather, captureRequestId = "") {
      const body = new FormData();
      body.append("plant_id", plantId);
      body.append("image", image, image.name || "crop-photo.jpg");
      if (captureRequestId) body.append("capture_request_id", captureRequestId);
      if (weather?.temperature_c != null) body.append("temperature", weather.temperature_c);
      if (weather?.humidity_percent != null) body.append("humidity", weather.humidity_percent);
      return send("/api/crop-snapshots", { method: "POST", body }, true);
    },

    requestCropCapture(plantId) { return postJson("/api/crop-capture-requests", { plant_id: plantId }, true); },
    nextCropCapture(plantId) { return send(`/api/crop-capture-requests/next?plant_id=${plantId}`, {}, true); },

    cropSnapshots(plantId) {
      return send(`/api/crop-snapshots?plant_id=${plantId}&limit=24`);
    },

    deleteCropSnapshot(snapshotId) {
      return send(`/api/crop-snapshots/${snapshotId}`, { method: "DELETE" }, true);
    },

    cropAlerts(plantId) {
      return send(`/api/crop-alerts?plant_id=${plantId}&active_only=true`);
    },

    architectureMetrics(plantId) {
      const suffix = plantId ? `?plant_id=${encodeURIComponent(plantId)}` : "";
      return send(`/api/architecture-metrics${suffix}`);
    },

    async cropSnapshotImage(snapshotId) {
      const response = await send(`/api/crop-snapshots/${snapshotId}/image`, {}, false, true);
      return URL.createObjectURL(await response.blob());
    },

    acknowledgeCropAlert(alertId) {
      return postJson(`/api/crop-alerts/${alertId}/acknowledge`, {}, true);
    },

    weather() {
      return send("/api/weather");
    },

    assistant(question) {
      return postJson("/api/assistant", question, true);
    },

    identify(image) {
      return upload("/api/identify", { image });
    },

    detectProfile(image) {
      return upload("/api/profile-detect", { image });
    },

    scan(plantId, image) {
      return upload(`/api/phytocare/scan?plant_id=${plantId}`, { image });
    },

    compare(plantId, before, after) {
      return upload(`/api/phytocare/compare?plant_id=${plantId}`, { before, after });
    },

    rescue(plantId) {
      return postJson("/api/phytocare/rescue", { plant_id: Number(plantId) }, true);
    },

    history(plantId) {
      return send(`/api/phytocare/history?plant_id=${plantId}`);
    },

    careEvents(plantId) {
      return send(`/api/care-events?plant_id=${plantId}`);
    },

    addCareEvent(event) {
      return postJson("/api/care-events", event, true);
    },

    hardware() {
      return send("/api/hardware");
    },

    command(command) {
      return postJson("/api/hardware/command", command, true);
    },

    anomalies() {
      return send("/api/anomalies");
    },

    incidentReplay(plantId, limit = 500) {
      const query = new URLSearchParams({ limit });
      if (plantId) query.set("plant_id", plantId);
      return send(`/api/incident-replay?${query}`);
    },

    changeSummary(plantId) {
      return postJson("/api/change-summary", { plant_id: Number(plantId || 0) }, true);
    },

    passport(plantId, weather) {
      const query = new URLSearchParams();
      addWeatherToQuery(query, weather);
      const suffix = query.size ? `?${query}` : "";
      return send(`/api/passport/${plantId}${suffix}`);
    },
  };
})();
