(() => {
  const getElement = (selector, root = document) => root.querySelector(selector);
  const getElements = (selector, root = document) => [
    ...root.querySelectorAll(selector),
  ];
  const state = {
    page: document.body.dataset.page || "overview",
    profiles: [],
    activeId: localStorage.getItem("pg_active_plant") || "",
    latest: null,
    readings: [],
    hardware: {},
    weather: JSON.parse(localStorage.getItem("pg_weather") || "null"),
    moistureChart: null,
    lightChart: null,
    incidentChart: null,
    incidentReplay: null,
    pollTimer: null,
    busy: false,
    refreshing: false,
    lastTableSignature: "",
    monitorLoadedPlantId: null,
    monitorHistoryReady: false,
    monitorHistoryLoading: false,
    monitorHistoryRetryAt: 0,
    monitorLastReadingId: 0,
    monitorLastReplayAt: 0,
    monitorLastPredictionAt: 0,
    monitorLastCropWatchAt: 0,
    monitorReplayLoading: false,
    monitorPredictionLoading: false,
    monitorCropWatchLoading: false,
    overviewLastSummaryAt: 0,
    overviewSummaryLoading: false,
    overviewSummaryPlantId: null,
    monitorDetailsSignature: "",
    monitorChartSignature: "",
    phytocareHistory: [],
    saplocareDueTime: null,
    wateringPrediction: null,
    autoThresholdManuallyEdited: false,
    activeProfileSyncedId: null,
    cropCameraStream: null,
    cropCaptureTimer: null,
    cropSnapshotSignature: null,
    architectureMetrics: null,
    overviewData: null,
  };
  const refreshIcons = () => {
    if (window.lucide?.createIcons)
      lucide.createIcons({ attrs: { "stroke-width": 1.8 } });
  };
  const escapeHtml = (value) =>
    String(value ?? "").replace(
      /[&<>"']/g,
      (c) =>
        ({
          "&": "&amp;",
          "<": "&lt;",
          ">": "&gt;",
          '"': "&quot;",
          "'": "&#39;",
        })[c],
    );
  function setTheme(theme) {
    const nextTheme = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = nextTheme;
    localStorage.setItem("saploguard_theme", nextTheme);
    const toggle = getElement("#theme-toggle");
    if (toggle) {
      const nextLabel = nextTheme === "dark" ? "Switch to light mode" : "Switch to dark mode";
      toggle.textContent = nextTheme === "dark" ? "☀" : "☾";
      toggle.title = nextLabel;
    }
    const themeColor = getElement('meta[name="theme-color"]');
    if (themeColor) themeColor.content = nextTheme === "dark" ? "#252c27" : "#F1F4F7";
  }
  setTheme(localStorage.getItem("saploguard_theme") || "light");
  getElement("#theme-toggle")?.addEventListener("click", () => {
    setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
  });
  const setText = (selector, value) => {
    const element = getElement(selector);
    if (element) element.textContent = value;
  };
  const formatValue = (value, suffix = "") =>
    value === null || value === undefined || value === "" ? "—" : `${value}${suffix}`;
  function parseDateTime(value) {
    if (value instanceof Date) return value;
    if (typeof value === "string" && /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}$/.test(value)) {
      return new Date(`${value.replace(" ", "T")}Z`);
    }
    return new Date(value);
  }
  const formatDateTime = (value) => {
    if (!value) return "—";
    const date = parseDateTime(value);
    return Number.isNaN(date.getTime())
      ? String(value)
      : date.toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });
  };
  const toast = (message, type = "success", title = "") => {
    const toastElement = document.createElement("div");
    toastElement.className = `toast ${type === "error" ? "error" : ""}`;
    toastElement.innerHTML = `${title ? `<b>${escapeHtml(title)}</b>` : ""}${escapeHtml(message)}`;
    getElement("#toast-region").append(toastElement);
    setTimeout(() => toastElement.remove(), 4800);
  };
  const showLoading = (
    title,
    copy = "Please wait while SAPLOGUARD processes your request.",
  ) => {
    getElement("#loading-title").textContent = title;
    getElement("#loading-copy").textContent = copy;
    getElement("#loading-overlay").classList.remove("hidden");
  };
  const hideLoading = () => getElement("#loading-overlay").classList.add("hidden");
  async function withLoading(title, action, description) {
    if (state.busy) return;
    state.busy = true;
    showLoading(title, description);
    try {
      return await action();
    } catch (error) {
      toast(error.message, "error", "Something needs attention");
      throw error;
    } finally {
      hideLoading();
      state.busy = false;
    }
  }
  const getActivePlant = () =>
    state.profiles.find((profile) => String(profile.id) === String(state.activeId)) || null;
  const setStatus = (online, text = "") => {
    document.body.dataset.connection = online ? "online" : "offline";
    if (text) document.body.dataset.connectionMessage = text;
  };
  function populateProfiles() {
    const select = getElement("#active-plant");
    const selectedPlantId = state.activeId;
    select.innerHTML =
      `<option value="">Select a plant</option>` +
      state.profiles
        .map((profile) =>
          `<option value="${profile.id}">${escapeHtml(profile.name)}${profile.species ? ` · ${escapeHtml(profile.species)}` : ""}</option>`,
        )
        .join("");
    if (state.profiles.some((profile) => String(profile.id) === String(selectedPlantId)))
      select.value = selectedPlantId;
    else {
      state.activeId = state.profiles[0] ? String(state.profiles[0].id) : "";
      select.value = state.activeId;
      localStorage.setItem("pg_active_plant", state.activeId);
    }
    const profileCount = getElement("#profile-count");
    if (profileCount) profileCount.textContent = `${state.profiles.length} PLANT${state.profiles.length === 1 ? "" : "S"}`;
    renderProfiles();
    const selectedProfile = getActivePlant();
    const helperPlant = getElement("#helper-plant-name");
    if (helperPlant) helperPlant.textContent = selectedProfile ? `${selectedProfile.name}${selectedProfile.species ? ` · ${selectedProfile.species}` : ""}` : "No plant selected";
    const saplocarePlant = getElement("#saplocare-plant");
    if (saplocarePlant) saplocarePlant.textContent = selectedProfile ? `Selected plant: ${selectedProfile.name}` : "Selected plant: —";
    loadProfileCsv().catch(() => {});
  }
  async function loadProfileCsv() {
    const profile = getActivePlant();
    const selectors = [
      getElement("#profile-csv-select"),
      getElement("#monitor-csv-select"),
    ].filter(Boolean);

    if (selectors.length === 0) return;

    if (!profile) {
      selectors.forEach((select) => {
        select.innerHTML = '<option value="">Select a plant first</option>';
      });
      setText("#profile-csv-active", "No file selected");
      setText("#monitor-csv-active", "No profile CSV selected");
      return;
    }

    const response = await PGApi.profileCsv(profile.id);
    const options = response.items.map((file) => {
      const belongsToAnotherPlant =
        file.plant_id && Number(file.plant_id) !== Number(profile.id);
      const ownerNote = belongsToAnotherPlant ? ` · profile ${file.plant_id}` : "";
      return `<option value="${escapeHtml(file.filename)}">${escapeHtml(file.filename)}${ownerNote}</option>`;
    });

    selectors.forEach((select) => {
      select.innerHTML = '<option value="">Choose a CSV file</option>' + options.join("");
      select.value = response.selected || "";
    });

    setText("#profile-csv-active", response.selected || "No file selected");
    setText(
      "#monitor-csv-active",
      response.selected ? `Linked file: ${response.selected}` : "No profile CSV selected",
    );
  }
  async function setProfileCsv(filename, confirmCross = false) {
    if (!state.activeId) {
      toast("Select a plant profile first.", "error");
      return;
    }
    const linked = await PGApi.selectProfileCsv(state.activeId, filename, confirmCross);
    await loadProfileCsv();
    toast(`Linked ${linked.filename} to this profile.`);
  }
  function setMetric(id, value, unit = "") {
    const target = getElement(`#${id}`);
    if (target) target.innerHTML = `${escapeHtml(value)}<small>${escapeHtml(unit)}</small>`;
  }
  function calibratedMoisture(raw, profile) {
    if (
      raw == null ||
      !profile ||
      profile.moisture_min == null ||
      profile.moisture_max == null ||
      Number(profile.moisture_max) <= Number(profile.moisture_min)
    )
      return null;
    return Math.max(
      0,
      Math.min(
        100,
        ((Number(profile.moisture_max) - Number(raw)) /
          (Number(profile.moisture_max) - Number(profile.moisture_min))) *
          100,
      ),
    );
  }
  function moisturePercentToRawAdc(percent, profile) {
    if (
      percent == null ||
      !Number.isFinite(Number(percent)) ||
      !profile ||
      profile.moisture_min == null ||
      profile.moisture_max == null ||
      Number(profile.moisture_max) <= Number(profile.moisture_min)
    ) return null;
    const wet = Number(profile.moisture_min);
    const dry = Number(profile.moisture_max);
    return Math.round(dry - (Number(percent) / 100) * (dry - wet));
  }
  function calculatePercentageChange(currentValue, previousValue) {
    if (currentValue == null || previousValue == null) return "—";
    if (Number(previousValue) === 0) return Number(currentValue) === 0 ? "0.0%" : "—";
    const change = ((Number(currentValue) - Number(previousValue)) / Math.abs(Number(previousValue))) * 100;
    return `${change > 0 ? "+" : ""}${change.toFixed(1)}%`;
  }
  function updateChangeIndicator(selector, changeText) {
    const indicator = getElement(selector);
    const changeValue = Number.parseFloat(changeText);
    indicator.className = "reading-change";
    if (!Number.isFinite(changeValue)) {
      indicator.textContent = "Change —";
      return;
    }
    if (changeValue > 0) {
      indicator.classList.add("change-up");
      indicator.textContent = `↑ ${Math.abs(changeValue).toFixed(1)}%`;
    } else if (changeValue < 0) {
      indicator.classList.add("change-down");
      indicator.textContent = `↓ ${Math.abs(changeValue).toFixed(1)}%`;
    } else {
      indicator.textContent = "→ 0.0%";
    }
  }
  function renderMetrics() {
    const latestReading = state.latest || {};
    const profile = getActivePlant();
    const calibratedMoisturePercent = calibratedMoisture(latestReading.moisture, profile);

    if (getElement("#metric-moisture")) {
      setMetric("metric-moisture", calibratedMoisturePercent == null ? formatValue(latestReading.moisture) : calibratedMoisturePercent.toFixed(1), calibratedMoisturePercent == null ? "ADC" : "%");
      setText("#moisture-sub", calibratedMoisturePercent == null ? (latestReading.moisture == null ? "Waiting for sensor data" : "Raw sensor reading · add profile calibration for %") : "Calibrated from profile");
      setMetric("metric-light", formatValue(latestReading.light), "ADC");
      setMetric("metric-temp", formatValue(state.weather?.temperature_c), "°C");
      setMetric("metric-humidity", formatValue(state.weather?.humidity_percent), "%");
    }

    if (getElement("#monitor-moisture")) {
      setText("#monitor-moisture", formatValue(latestReading.moisture));
      setText("#monitor-moisture-pct", calibratedMoisturePercent == null ? "Uncalibrated ADC" : `${calibratedMoisturePercent.toFixed(1)}% calibrated`);
      setText("#monitor-light", formatValue(latestReading.light));
      setText("#weather-temp", state.weather ? `${Number(state.weather.temperature_c).toFixed(1)}°` : "—°");
      setText("#weather-humidity", state.weather ? `${state.weather.humidity_percent}%` : "—%");
      setText("#weather-time", state.weather?.time ? formatDateTime(state.weather.time) : "Not fetched");
    }
  }

  function calculateLocalEnvironmentScore(readings, profile, weather) {
    if (!profile) return null;
    const checks = [
      ["moisture", "moisture_min", "moisture_max", "soil moisture"],
      ["light", "light_min", "light_max", "light"],
      ["temperature", "temperature_min", "temperature_max", "temperature"],
      ["humidity", "humidity_min", "humidity_max", "humidity"],
    ];
    const scores = [];
    checks.forEach(([readingKey, minKey, maxKey, label]) => {
      const value = readingKey === "temperature" ? weather?.temperature_c
        : readingKey === "humidity" ? weather?.humidity_percent
          : readings?.[readingKey];
      const low = Number(profile[minKey]);
      const high = Number(profile[maxKey]);
      if (value == null || profile[minKey] == null || profile[maxKey] == null || high < low) return;
      const span = Math.max(high - low, 1);
      const distance = value < low ? low - value : value > high ? value - high : 0;
      scores.push({ label, score: Math.round(Math.max(0, 100 - 100 * distance / span)), outside: distance > 0 });
    });
    if (!scores.length) return null;
    const score = Math.round(scores.reduce((total, item) => total + item.score, 0) / scores.length);
    const outside = scores.filter((item) => item.outside).map((item) => item.label);
    return {
      score,
      explanation: outside.length
        ? `Score uses ${scores.length} available readings. ${outside.join(" and ")} ${outside.length === 1 ? "is" : "are"} outside the profile range.`
        : `All ${scores.length} available readings are within the profile ranges.`,
    };
  }

  function renderOverview(data) {
    if (!getElement("#system-banner")) return;
    state.latest = data.latest || state.latest;
    state.hardware = data.hardware || state.hardware;
    const selectedPlant = getActivePlant();
    const score = data.score?.score != null
      ? data.score
      : calculateLocalEnvironmentScore(state.latest, selectedPlant, state.weather);
    state.wateringPrediction = data.watering_prediction || null;
    renderCropAlertBanner(data.latest_crop_alert || null);
    renderMetrics();
    renderWateringPrediction();
    getElement("#overview-plant-name").textContent = selectedPlant?.name || "No plant selected";
    getElement("#overview-plant-species").textContent =
      selectedPlant?.species ||
      (selectedPlant
        ? "Species not recorded"
        : "Create a profile to personalise monitoring.");
    if (score && score.score != null) {
      getElement("#suitability-value").innerHTML = `${score.score}<small>/100</small>`;
      getElement("#suitability-value").dataset.score = score.score;
      getElement("#score-ring-value").textContent = score.score;
      getElement("#score-ring").style.background =
        `conic-gradient(#347650 ${score.score * 3.6}deg,#E3E8EF 0deg)`;
      getElement("#score-explain").textContent = score.explanation;
    } else {
      getElement("#suitability-value").innerHTML = `—<small>/100</small>`;
      getElement("#suitability-value").dataset.score = "0";
      getElement("#score-ring-value").textContent = "—";
      getElement("#score-ring").style.background =
        "conic-gradient(#E3E8EF 0deg,#E3E8EF 360deg)";
      getElement("#score-explain").textContent =
        selectedPlant
          ? "Set target ranges and collect readings to calculate the environment score."
          : "Select a plant profile to see its environment score.";
    }
    const online = Boolean(state.hardware?.arduino_connected);
    setStatus(
      PGApi.connected(),
      online
        ? "Arduino logger online"
        : "API connected · Arduino logger offline",
    );
    const banner = getElement("#system-banner");
    if (online) {
      banner.classList.add("hidden");
    } else {
      banner.classList.remove("hidden");
      banner.querySelector("b").textContent = PGApi.connected()
        ? "Arduino logger offline"
        : "API not connected";
      banner.querySelector("p").textContent = PGApi.connected()
        ? "Start python main.py to receive sensor readings."
        : "Start the API and Arduino logger to receive readings.";
    }
    const careEvents = (data.care_events || [])
      .filter((event) => !/rescue plan|daily summary/i.test(event.event_type || ""))
      .map((event) => ({ title: event.event_type, notes: event.notes || "Care event recorded", timestamp: event.timestamp }));
    const commandEvents = (data.hardware_commands || []).map((command) => ({
      title: `Hardware action · ${command.command}`,
      notes: `${command.status}${command.result ? ` · ${command.result}` : ""}`,
      timestamp: command.created_at,
    }));
    const sensorAlerts = (data.anomalies || []).map((anomaly) => ({
      title: `Sensor alert · ${anomaly.sensor}`,
      notes: anomaly.message,
      timestamp: anomaly.timestamp,
    }));
    const wateringEvents = (data.watering_events || []).map((event) => ({
      title: event.status === "AUTO_ON" ? "Automatic watering" : event.status === "ON" ? "Manual watering" : `Pump · ${event.status.replaceAll("_", " ").toLowerCase()}`,
      notes: `${event.duration_ms || 0} ms${event.safeguard_result ? ` · ${event.safeguard_result.replaceAll("_", " ").toLowerCase()}` : ""}`,
      timestamp: event.timestamp,
    }));
    const recentEvents = [...careEvents, ...commandEvents, ...sensorAlerts, ...wateringEvents]
      .sort((first, second) => parseDateTime(second.timestamp).getTime() - parseDateTime(first.timestamp).getTime())
      .slice(0, 5);
    getElement("#recent-activity").innerHTML = recentEvents.length
      ? recentEvents.map((event) =>
          `<div class="activity-item"><div><b>${escapeHtml(event.title)}</b><p>${escapeHtml(event.notes)} · ${escapeHtml(formatDateTime(event.timestamp))}</p></div></div>`,
        ).join("")
      : '<div class="empty-line">No care events, hardware actions or sensor alerts recorded yet.</div>';
    renderChanges();
  }

  function renderRecentActivity(items) {
    const list = getElement("#recent-activity");
    if (!list) return;
    const recentItems = (items || [])
      .filter((item) => !/rescue plan|daily summary/i.test(item.event_type || ""))
      .sort((first, second) => {
        const firstTime = parseDateTime(first.timestamp).getTime() || 0;
        const secondTime = parseDateTime(second.timestamp).getTime() || 0;
        return secondTime - firstTime;
      })
      .slice(0, 5);
    list.innerHTML = recentItems.length
      ? recentItems.map((item) => `<div class="activity-item"><div><b>${escapeHtml(item.event_type || item.sensor || "Recorded activity")}</b><p>${escapeHtml(item.notes || item.message || "Care event recorded")} · ${escapeHtml(formatDateTime(item.timestamp))}</p></div></div>`).join("")
      : '<div class="empty-line">No care events or sensor alerts recorded for this plant yet.</div>';
  }

  function renderWateringPrediction() {
    const prediction = state.wateringPrediction;
    if (!prediction) return;

    let depletionText = `Learning · ${prediction.samples} calibrated readings`;
    if (prediction.status === "ready") {
      depletionText = `${prediction.depletion_rate}%/hour · factor ${prediction.water_factor}×`;
    }

    let timeText = "—";
    if (prediction.hours_to_threshold != null) {
      timeText = `${prediction.hours_to_threshold} hours`;
    }

    let temperatureText = "Within configured range";
    if (prediction.temperature_out_of_range) {
      temperatureText = `Outside range · clamped to ${prediction.bounded_temperature}°C`;
    }

    setText("#moisture-depletion", depletionText);
    setText(
      "#moisture-threshold-time",
      timeText === "—" ? "Time to threshold —" : `${timeText} to threshold`,
    );
    setText("#moisture-suggested", `${prediction.suggested_threshold_percent}%`);
    setText("#moisture-temperature-state", temperatureText);

    const plant = getActivePlant();
    const hasPlant = Boolean(plant);
    let learningMessage = `Learning · ${prediction.samples} calibrated readings`;
    if (prediction.status === "ready") {
      learningMessage = `Estimate uses ${prediction.samples} calibrated readings.`;
    }
    if (prediction.temperature_out_of_range) {
      learningMessage += " Temperature is outside the set range; the target is clamped.";
    }

    setText("#watering-ml-status", hasPlant ? learningMessage : "Select a plant profile to view a suggestion.");
    setText("#watering-ml-rate", depletionText);
    setText("#watering-ml-hours", timeText);
    setText("#watering-ml-mae", prediction.mae_percent_points == null ? "Need more holdout readings" : `${prediction.mae_percent_points} · ${prediction.validation_samples} checks`);
    setText("#watering-ml-baseline", prediction.persistence_mae_percent_points == null ? "Need more holdout readings" : `${prediction.persistence_mae_percent_points} · same checks`);
    const improvement = prediction.baseline_improvement_percent;
    setText("#watering-ml-benchmark", improvement == null ? "Validation uses the same held-out readings for both estimates." : improvement > 0 ? `Trend model beats persistence by ${improvement}% across ${prediction.validation_samples} checks.` : `Trend model does not beat persistence across these ${prediction.validation_samples} checks.`);
    setText("#watering-ml-threshold", `${prediction.suggested_threshold_percent}%`);
    setText("#watering-ml-factor", `${prediction.water_factor}×`);

    let temperatureRange = "Not configured";
    let moistureTargets = "Same target at both temperatures";
    if (plant) {
      const lowTemp = plant.watering_temp_min ?? plant.temperature_min;
      const highTemp = plant.watering_temp_max ?? plant.temperature_max;
      if (lowTemp != null && highTemp != null) {
        temperatureRange = `${lowTemp}–${highTemp} °C`;
      }
      const coolTarget = plant.watering_threshold_cold ?? plant.watering_threshold_percent;
      const warmTarget = plant.watering_threshold_hot ?? plant.watering_threshold_percent;
      moistureTargets = `${coolTarget ?? "—"}% / ${warmTarget ?? "—"}%`;
      const manualInput = getElement("#watering-manual-threshold");
      if (manualInput && document.activeElement !== manualInput) {
        manualInput.value = plant.watering_threshold_percent ?? "";
      }
    }
    setText("#watering-ml-temperature", temperatureRange);
    setText("#watering-ml-targets", moistureTargets);
    const adcInput = getElement("#auto-threshold");
    const adcNote = getElement("#auto-threshold-note");
    if (adcInput && plant && !state.autoThresholdManuallyEdited) {
      const profileThreshold = prediction.applied_threshold_percent ?? plant.watering_threshold_percent;
      const targetAdc = moisturePercentToRawAdc(profileThreshold ?? prediction.suggested_threshold_percent, plant);
      if (targetAdc != null) {
        adcInput.value = String(targetAdc);
        if (adcNote) adcNote.textContent = state.hardware?.auto_enabled
          ? `Profile target is ${profileThreshold ?? prediction.suggested_threshold_percent}% (ADC ${targetAdc}). Auto-watering is already on; disable and re-enable it to send this threshold to the Arduino.`
          : `Profile target ${profileThreshold ?? prediction.suggested_threshold_percent}% converts to raw ADC ${targetAdc}. Confirm calibration, then enable auto-watering to send it to the Arduino.`;
      } else if (adcNote) {
        adcNote.textContent = "Set wet and dry moisture ADC calibration in the plant profile to convert the model’s percentage into an Arduino threshold.";
      }
    }
  }
  function renderChanges() {
    if (!getElement("#overview-change-moisture")) return;
    const readings = state.readings || [];
    if (readings.length < 2) {
      updateChangeIndicator("#overview-change-moisture", "—");
      updateChangeIndicator("#overview-change-light", "—");
      return;
    }
    const firstReading = readings[0];
    const latestReading = readings[readings.length - 1];
    const profile = getActivePlant();
    const firstMoisture = calibratedMoisture(firstReading.moisture, profile);
    const latestMoisture = calibratedMoisture(latestReading.moisture, profile);
    const moistureChange = calculatePercentageChange(latestMoisture ?? latestReading.moisture, firstMoisture ?? firstReading.moisture);
    const lightChange = calculatePercentageChange(latestReading.light, firstReading.light);
    updateChangeIndicator("#overview-change-moisture", moistureChange);
    updateChangeIndicator("#overview-change-light", lightChange);
  }

  function getFilteredReadings() {
    const selectedRange = getElement("#monitor-period")?.value || "24h";
    const rangeHours = { "24h": 24, "7d": 24 * 7, "30d": 24 * 30 };
    if (selectedRange === "all") return state.readings || [];
    const maximumAge = (rangeHours[selectedRange] || 24) * 60 * 60 * 1000;
    const cutoffTime = Date.now() - maximumAge;
    return (state.readings || []).filter((reading) => {
      const readingTime = parseDateTime(reading.timestamp).getTime();
      return Number.isNaN(readingTime) || readingTime >= cutoffTime;
    });
  }

  function renderMonitorDetails() {
    if (state.page !== "monitoring") return;
    const readings = getFilteredReadings();
    const signature = `${state.activeId}:${state.hardware?.arduino_connected}:${getElement("#monitor-period")?.value || "24h"}:${readings.length}:${readings.at(-1)?.id || ""}`;
    if (signature === state.monitorDetailsSignature) return;
    state.monitorDetailsSignature = signature;
    const current = readings.length ? readings[readings.length - 1] : state.latest || {};
    const previous = readings.length > 1 ? readings[readings.length - 2] : null;
    const profile = getActivePlant();
    const getRangeText = (minimum, maximum) => minimum == null || maximum == null ? "Not set" : `${minimum} – ${maximum} ADC`;
    const getMinimumMaximum = (key) => {
      const values = readings.map((reading) => Number(reading[key])).filter(Number.isFinite);
      return values.length
        ? `${values.reduce((minimum, value) => Math.min(minimum, value), Infinity)} / ${values.reduce((maximum, value) => Math.max(maximum, value), -Infinity)}`
        : "— / —";
    };
    getElement("#monitor-moisture").textContent = formatValue(current.moisture);
    getElement("#monitor-moisture-pct").textContent = calibratedMoisture(current.moisture, profile) == null ? "Uncalibrated ADC" : `${calibratedMoisture(current.moisture, profile).toFixed(1)}% calibrated`;
    getElement("#monitor-moisture-previous").textContent = formatValue(previous?.moisture);
    getElement("#monitor-moisture-change").textContent = previous ? calculatePercentageChange(current.moisture, previous.moisture) : "—";
    getElement("#monitor-moisture-minmax").textContent = getMinimumMaximum("moisture");
    getElement("#monitor-moisture-range").textContent = getRangeText(profile?.moisture_min, profile?.moisture_max);
    getElement("#monitor-moisture-sensor-state").textContent = state.hardware?.arduino_connected && current.moisture != null ? "Reporting" : "No live data";
    getElement("#monitor-light-previous").textContent = formatValue(previous?.light);
    getElement("#monitor-light-change").textContent = previous ? calculatePercentageChange(current.light, previous.light) : "—";
    getElement("#monitor-light-minmax").textContent = getMinimumMaximum("light");
    getElement("#monitor-light-range").textContent = getRangeText(profile?.light_min, profile?.light_max);
    getElement("#monitor-light-sensor-state").textContent = state.hardware?.arduino_connected && current.light != null ? "Reporting" : "No live data";
    const shownCount = Math.min(state.readings.length, 200);
    getElement("#csv-record-count").textContent = state.readings.length > shownCount
      ? `Showing ${shownCount} latest of ${state.readings.length} readings`
      : `${state.readings.length} recorded sensor samples`;
  }

  function drawCharts() {
    if (!window.Chart || state.page !== "monitoring") return;
    const readings = getFilteredReadings();
    const signature = `${state.activeId}:${getElement("#monitor-period")?.value || "24h"}:${readings.length}:${readings.at(-1)?.id || ""}`;
    if (signature === state.monitorChartSignature) return;
    state.monitorChartSignature = signature;
    const stride = Math.max(1, Math.ceil(readings.length / 1200));
    const sampledReadings = stride > 1 ? readings.filter((_, index) => index % stride === 0) : readings;
    const chartReadings = stride > 1 && sampledReadings.at(-1)?.id !== readings.at(-1)?.id
      ? [...sampledReadings, readings.at(-1)]
      : sampledReadings;
    const labels = chartReadings.map((reading) => {
      const readingTime = parseDateTime(reading.timestamp);
      return Number.isNaN(readingTime.getTime()) ? "" : readingTime.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
    });
    const chartOptions = {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { color: "#64748B", maxTicksLimit: 8, font: { size: 10 } } },
        y: { grid: { color: "rgba(71, 85, 105, 0.14)" }, ticks: { color: "#64748B", font: { size: 10 } } },
      },
      elements: { line: { tension: 0.25 } },
    };
    const chartDetails = [
      { canvasId: "#monitor-moisture-chart", stateKey: "moistureChart", label: "Moisture ADC", field: "moisture", border: "#347650" },
      { canvasId: "#monitor-light-chart", stateKey: "lightChart", label: "Light ADC", field: "light", border: "#C98528" },
    ];
    chartDetails.forEach((details) => {
      const canvas = getElement(details.canvasId);
      if (!canvas) return;
      const chartData = {
        labels,
        datasets: [{
          label: details.label,
          data: chartReadings.map((reading) => reading[details.field]),
          borderColor: details.border,
          backgroundColor: "transparent",
          pointRadius: 0,
          borderWidth: 2,
          fill: false,
        }],
      };
      if (state[details.stateKey]) {
        state[details.stateKey].data = chartData;
        state[details.stateKey].update("none");
      } else {
        state[details.stateKey] = new Chart(canvas, { type: "line", data: chartData, options: chartOptions });
      }
    });
    getElement("#monitor-chart-empty").classList.toggle("hidden", readings.length > 0);
    renderMonitorDetails();
  }

  function renderIncidentReplay() {
    if (state.page !== "monitoring") return;
    const bundle = state.incidentReplay || {};
    const rows = bundle.readings || [];
    const slider = getElement("#replay-position");
    const empty = getElement("#incident-empty");
    if (!rows.length) {
      slider.disabled = true;
      slider.min = 0;
      slider.max = 0;
      getElement("#replay-time").textContent = "Waiting for data";
      getElement("#replay-values").textContent = "Moisture — · Light —";
      getElement("#incident-events").innerHTML =
        '<div class="empty-line">No sensor or care events available yet.</div>';
      empty.classList.remove("hidden");
      if (state.incidentChart) {
        state.incidentChart.destroy();
        state.incidentChart = null;
      }
      return;
    }
    empty.classList.add("hidden");
    slider.disabled = false;
    slider.min = 0;
    slider.max = rows.length - 1;
    if (slider.dataset.initialized !== "yes") {
      slider.value = String(rows.length - 1);
      slider.dataset.initialized = "yes";
    }
    const index = Math.min(
      Number(slider.value || rows.length - 1),
      rows.length - 1,
    );
    slider.value = String(index);
    const selected = rows[index];
    getElement("#replay-time").textContent = formatDateTime(selected.timestamp);
    getElement("#replay-values").textContent =
      `Moisture ${formatValue(selected.moisture)} ADC · Light ${formatValue(selected.light)} ADC`;
    const labels = rows.map((reading) => {
      const readingTime = parseDateTime(reading.timestamp);
      return Number.isNaN(readingTime.getTime())
        ? ""
        : readingTime.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
    });
    const datasets = [
      {
        label: "Moisture ADC",
        data: rows.map((reading) => reading.moisture),
        borderColor: "#347650",
        pointRadius: 0,
        borderWidth: 2,
        tension: 0.3,
      },
      {
        label: "Light ADC",
        data: rows.map((reading) => reading.light),
        borderColor: "#C98528",
        pointRadius: 0,
        borderWidth: 2,
        tension: 0.3,
      },
      {
        label: "Replay position",
        data: rows.map((reading, readingIndex) => readingIndex === index ? reading.moisture : null),
        borderColor: "#BF555B",
        backgroundColor: "#BF555B",
        pointRadius: 4,
        showLine: false,
        yAxisID: "y",
      },
    ];
    const canvas = getElement("#incident-chart");
    if (state.incidentChart) {
      state.incidentChart.data.labels = labels;
      state.incidentChart.data.datasets = datasets;
      state.incidentChart.update("none");
    } else if (window.Chart && canvas)
      state.incidentChart = new Chart(canvas, {
        type: "line",
        data: { labels, datasets },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          plugins: {
            legend: {
              display: true,
              labels: { boxWidth: 8, font: { size: 9 } },
            },
          },
          scales: {
            x: {
              grid: { display: false },
              ticks: { color: "#64748B", maxTicksLimit: 7, font: { size: 8 } },
            },
            y: { grid: { color: "rgba(71, 85, 105, 0.14)" }, ticks: { color: "#64748B", font: { size: 8 } } },
          },
          elements: { line: { tension: 0.3 } },
        },
      });
    const events = [
      ...(bundle.care_events || []).map((careEvent) => ({ ...careEvent, kind: "CARE" })),
      ...(bundle.watering_decisions || []).map((decision) => ({ ...decision, event_type: "ML watering decision", notes: `${decision.decision || "Prediction"} · depletion ${decision.depletion_rate ?? "learning"}%/hour · threshold ${decision.applied_threshold ?? decision.suggested_threshold}% · water factor ${decision.water_factor}×`, kind: "ML" })),
      ...(bundle.crop_alerts || []).map((alert) => ({ ...alert, event_type: `${alert.severity.toUpperCase()} crop issue`, notes: `${alert.summary} · ${alert.action}`, kind: "CROP ALERT" })),
      ...(bundle.saved_anomalies || []).map((flag) => ({ ...flag, event_type: `Saved sensor flag · ${flag.sensor}`, notes: flag.message, kind: "DATA FLAG" })),
      ...(bundle.anomalies || []).map((anomaly) => ({
        ...anomaly,
        event_type: "Anomaly",
        notes: anomaly.message,
        kind: "DATA FLAG",
      })),
    ]
      .sort((firstEvent, secondEvent) => parseDateTime(secondEvent.timestamp) - parseDateTime(firstEvent.timestamp))
      .slice(0, 8);
    getElement("#incident-events").innerHTML = events.length
      ? events
          .map((event) =>
            `<div class="incident-event"><span class="incident-tag ${event.kind === "DATA FLAG" ? "flag" : ""}">${escapeHtml(event.kind)}</span><div><b>${escapeHtml(event.event_type || event.sensor || "Recorded event")}</b><p>${escapeHtml(event.notes || event.message || "Recorded event")}</p><small>${escapeHtml(formatDateTime(event.timestamp))}</small></div></div>`,
          )
          .join("")
      : '<div class="empty-line">No care events or anomalies were recorded in this replay window.</div>';
    getElement("#incident-note").textContent =
      `${bundle.record_count || rows.length} sensor readings · ${bundle.crop_snapshots?.length || 0} camera snapshots · ${bundle.care_events?.length || 0} care events · ${bundle.saved_anomalies?.length || 0} saved sensor flags. ${bundle.note || ""}`;
  }
  function renderReadingsTable() {
    if (state.page !== "monitoring") return;
    const signature = `${state.activeId}:${state.readings.length}:${state.readings.at(-1)?.id || ""}`;
    if (signature === state.lastTableSignature) return;
    state.lastTableSignature = signature;
    const rows = state.readings.slice(-200);
    getElement("#readings-table").innerHTML = rows.length
      ? rows.slice().reverse().map((reading) => {
          const recordedAt = escapeHtml(formatDateTime(reading.timestamp));
          return [
            `<tr><td>${recordedAt}</td><td>Soil moisture · ADC</td><td>${escapeHtml(formatValue(reading.moisture))}</td></tr>`,
            `<tr><td>${recordedAt}</td><td>Light · ADC</td><td>${escapeHtml(formatValue(reading.light))}</td></tr>`,
            `<tr><td>${recordedAt}</td><td>Fire sensor · digital</td><td>${escapeHtml(formatValue(reading.ir))}</td></tr>`,
          ].join("");
        }).join("")
      : '<tr><td colspan="3" class="empty-cell">No readings available. Start the local logger.</td></tr>';
  }
  function renderFireStatus() {
    const panel = getElement("#fire-status-panel");
    if (!panel) return;
    const signal = state.latest?.ir;
    const connected = Boolean(state.hardware.arduino_connected);
    const hasReading = signal === 0 || signal === 1;
    const detected = signal === 0;

    panel.classList.toggle("alert", connected && hasReading && detected);
    getElement("#fire-status-icon").innerHTML = `<i data-lucide="${detected && connected ? "flame" : "shield-check"}"></i>`;
    setText("#fire-signal-value", hasReading ? (detected ? "LOW · 0" : "HIGH · 1") : "—");
    setText("#fire-last-seen", connected ? formatDateTime(state.latest?.timestamp) : "No live connection");
    const signalCount = state.readings.filter((reading) => reading.ir === 0).length;
    setText("#fire-signal-count", String(signalCount));
    setText("#fire-auto-watering-status", state.hardware.auto_enabled ? "ON" : "OFF");

    if (!connected || !hasReading) {
      setText("#fire-status-title", connected ? "Waiting for fire sensor" : "Sensor offline");
      setText("#fire-status-description", connected
        ? "The Arduino is connected, but no valid fire-sensor input has been received yet."
        : "Connect the Arduino and start the local logger to view the sensor state.");
      setText("#fire-state-pill", "UNKNOWN");
    } else if (detected) {
      setText("#fire-status-title", "Fire detected");
      setText("#fire-status-description", "The sensor output is LOW. Treat this as an alert and check the area safely.");
      setText("#fire-state-pill", "ALERT");
    } else {
      setText("#fire-status-title", "No Fire detected");
      setText("#fire-status-description", "The sensor output is HIGH. SAPLOGUARD is receiving normal digital input.");
      setText("#fire-state-pill", "CLEAR");
    }
    refreshIcons();
  }

  const cropLoopKey = "pg_crop_loop_active";
  const cropDueKey = "pg_crop_next_capture";

  function showCropAlert(alert, bannerSelector, titleSelector, summarySelector, buttonSelector) {
    const banner = getElement(bannerSelector);
    if (!banner) return;
    banner.classList.toggle("hidden", !alert);
    if (!alert) return;

    const major = alert.severity === "major";
    banner.dataset.severity = major ? "major" : "minor";
    setText(titleSelector, major ? "Major crop alert" : "Crop issue detected · minor");
    const action = alert.action || alert.alert_action || "dashboard_flag";
    const actionNote = action === "buzzer_triggered"
      ? "The buzzer is pulsing and will stop automatically after its safety timeout."
      : major
        ? "Buzzer unavailable; dashboard alert remains active."
        : "Dashboard flag only; no buzzer was sounded.";
    setText(summarySelector, `${alert.summary || alert.condition || "Review the latest crop photo."} ${actionNote}`);

    const button = getElement(buttonSelector);
    if (button) {
      button.classList.remove("hidden");
      button.dataset.alertId = String(alert.id || alert.alert_id || "");
      button.textContent = major ? "Acknowledge / silence" : "Acknowledge issue";
    }
  }

  function renderCropAlertBanner(alert) {
    showCropAlert(alert, "#overview-crop-alert", "#overview-crop-alert-title",
      "#overview-crop-alert-summary", "#overview-crop-alert-ack");
    showCropAlert(alert, "#crop-alert-banner", "#crop-alert-title",
      "#crop-alert-summary", "#ack-crop-alert");
  }

  function renderCropSnapshots(items) {
    const list = getElement("#crop-snapshot-list");
    if (!list) return;
    const visibleItems = items.slice(0, 8);
    const signature = visibleItems.map((item) => `${item.id}:${item.timestamp}`).join("|");
    if (signature === state.cropSnapshotSignature) return;
    state.cropSnapshotSignature = signature;
    (state.cropImageUrls || []).forEach((url) => URL.revokeObjectURL(url));
    state.cropImageUrls = [];

    if (!items.length) {
      list.innerHTML = '<p class="empty-line">No camera snapshots saved for this plant yet.</p>';
      return;
    }

    const renderCard = (item) => {
      const assessment = item.assessment || {};
      const causes = (assessment.likely_causes || []).map(escapeHtml).join(" · ") || "None reported";
      const nextSteps = (assessment.recommended_next_steps || []).map(escapeHtml).join(" · ") || "Review the photo and sensor context.";
      const severity = escapeHtml((item.severity || "none").toUpperCase());
      return `<article class="crop-snapshot-card"><details open><summary>${severity} · ${escapeHtml(formatDateTime(item.timestamp))} · ${escapeHtml(assessment.condition || "Visual review")}</summary><img id="crop-snapshot-image-${item.id}" alt="Saved crop snapshot"/><div><p><b>Visible evidence:</b> ${(assessment.visible_evidence || []).map(escapeHtml).join(" · ") || "No issue recorded"}</p><p><b>Possible causes:</b> ${causes}</p><p><b>Next steps:</b> ${nextSteps}</p><small>${escapeHtml(assessment.confidence_note || "Image-only assessment; check the plant directly.")}</small></div></details><button class="button button-quiet delete-crop-snapshot" data-snapshot-id="${item.id}" type="button">Delete</button></article>`;
    };
    list.innerHTML = renderCard(visibleItems[0]) + (visibleItems.length > 1
      ? `<details class="older-crop-responses"><summary>Show ${visibleItems.length - 1} older responses</summary><div>${visibleItems.slice(1).map(renderCard).join("")}</div></details>`
      : "");

    visibleItems.forEach(async (item) => {
      try {
        const url = await PGApi.cropSnapshotImage(item.id);
        state.cropImageUrls.push(url);
        const image = getElement(`#crop-snapshot-image-${item.id}`);
        if (image) image.src = url;
      } catch (_) {
        // Leave the history card readable if a photo file is unavailable.
      }
    });
    list.querySelectorAll(".delete-crop-snapshot").forEach((button) => {
      button.addEventListener("click", async () => {
        if (!window.confirm("Delete this photo and its response?")) return;
        button.disabled = true;
        try {
          await PGApi.deleteCropSnapshot(button.dataset.snapshotId);
          state.cropImageUrls.forEach((url) => URL.revokeObjectURL(url));
          state.cropImageUrls = [];
          const refreshed = await PGApi.cropSnapshots(state.activeId);
          renderCropSnapshots(refreshed.items || []);
          toast("Photo response deleted.");
        } catch (error) {
          button.disabled = false;
          toast(error.message || "Could not delete the photo response.", "error");
        }
      });
    });
  }

  function renderArchitectureMetrics() {
    const metrics = state.architectureMetrics;
    if (!metrics) return;
    setText("#architecture-daily-captures", `${metrics.planned_snapshots_per_day} per day`);
    setText("#architecture-monthly-photos", `${metrics.snapshots_last_30_days} saved`);
    const pumpMinutes = metrics.recorded_pump_runtime_ms_last_30_days / 60000;
    setText("#architecture-pump-time", `${pumpMinutes.toFixed(1)} minutes`);

    const fieldNames = [
      "pump-flow", "water-cost", "camera-watts", "camera-minutes", "power-cost",
    ];
    const values = {};
    fieldNames.forEach((name) => {
      const field = getElement(`#estimate-${name}`);
      if (!field) return;
      const saved = localStorage.getItem(`pg_estimate_${name}`);
      if (saved !== null && document.activeElement !== field) field.value = saved;
      values[name] = field.value === "" ? null : Number(field.value);
    });

    const runtimeMinutes = pumpMinutes;
    const waterLitres = values["pump-flow"] == null
      ? null
      : runtimeMinutes * values["pump-flow"] / 1000;
    const cameraEnergyKwh = values["camera-watts"] == null || values["camera-minutes"] == null
      ? null
      : values["camera-watts"] * values["camera-minutes"] * metrics.planned_snapshots_per_day * 30 / 60 / 1000;

    let result = "";
    if (waterLitres == null) {
      result = "Add measured pump flow to estimate 30-day water use.";
    } else {
      result = `Estimated water: ${waterLitres.toFixed(2)} L over 30 days`;
      if (values["water-cost"] != null) {
        result += ` · Water cost: ₹${(waterLitres * values["water-cost"]).toFixed(2)}`;
      }
    }
    if (cameraEnergyKwh != null) {
      result += ` · Camera energy: ${cameraEnergyKwh.toFixed(3)} kWh`;
      if (values["power-cost"] != null) {
        result += ` · Power cost: ₹${(cameraEnergyKwh * values["power-cost"]).toFixed(2)}`;
      }
    } else {
      result += " · Enter camera power and minutes per photo to estimate energy.";
    }
    setText("#architecture-estimate", result);
  }

  function updateCompareButton() {
    const button = getElement("#compare-photos");
    if (button) {
      button.disabled = !(
        getElement("#before-photo")?.files[0] &&
        getElement("#after-photo")?.files[0] &&
        state.activeId
      );
    }
  }

  function updateComparePreview(inputId, previewId) {
    const input = getElement(inputId);
    const image = getElement(previewId);
    if (!input || !image) return;
    if (image.dataset.objectUrl) URL.revokeObjectURL(image.dataset.objectUrl);
    const file = input.files[0];
    image.dataset.objectUrl = file ? URL.createObjectURL(file) : "";
    image.src = image.dataset.objectUrl;
    image.closest(".upload-zone")?.classList.toggle("has-image", !!file);
    updateCompareButton();
  }

  async function refreshCropWatch() {
    if (!state.activeId || !PGApi.connected()) return;
    if (state.monitorCropWatchLoading) return;
    state.monitorCropWatchLoading = true;
    try {
      const [snapshots, alerts] = await Promise.all([
        PGApi.cropSnapshots(state.activeId),
        PGApi.cropAlerts(state.activeId),
      ]);
      renderCropSnapshots(snapshots.items || []);
      const alert = (alerts.items || [])[0] || null;
      renderCropAlertBanner(alert);
      state.monitorLastCropWatchAt = Date.now();
    } catch (error) {
      setText("#camera-state", "Local history unavailable");
    } finally {
      state.monitorCropWatchLoading = false;
    }
  }

  async function loadMonitorHistory(plantId) {
    const plantKey = String(plantId || "");
    if (state.monitorHistoryLoading || state.monitorHistoryReady || Date.now() < state.monitorHistoryRetryAt) return;
    state.monitorHistoryLoading = true;
    try {
      const history = await PGApi.readings(10000, plantId);
      if (state.page !== "monitoring" || String(state.activeId || "") !== plantKey) return;
      const byId = new Map([...history.items || [], ...state.readings].map((reading) => [reading.id, reading]));
      state.readings = [...byId.values()].sort((first, second) => first.id - second.id).slice(-10000);
      state.monitorLastReadingId = state.readings.reduce((lastId, reading) => Math.max(lastId, Number(reading.id) || 0), state.monitorLastReadingId);
      state.monitorHistoryReady = state.readings.length > 0;
      if (!state.monitorHistoryReady) state.monitorHistoryRetryAt = Date.now() + 10000;
      state.latest = state.readings.at(-1) || state.latest;
      state.lastTableSignature = "";
      state.monitorDetailsSignature = "";
      state.monitorChartSignature = "";
      renderMonitorDetails();
      drawCharts();
      renderReadingsTable();
    } catch (_) {
      state.monitorHistoryRetryAt = Date.now() + 60000;
    } finally {
      state.monitorHistoryLoading = false;
    }
  }

  function refreshMonitoringExtras(plantId) {
    const plantKey = String(plantId || "");
    if (Date.now() - state.monitorLastReplayAt >= 30000 && !state.monitorReplayLoading) {
      state.monitorLastReplayAt = Date.now();
      state.monitorReplayLoading = true;
      PGApi.incidentReplay(plantId || null, 500).then((replay) => {
        if (state.page === "monitoring" && String(state.activeId || "") === plantKey) {
          state.incidentReplay = replay;
          renderIncidentReplay();
        }
      }).catch(() => {}).finally(() => { state.monitorReplayLoading = false; });
    }
    refreshPredictionIfDue(plantId);
    if (Date.now() - state.monitorLastCropWatchAt >= 60000) refreshCropWatch();
  }

  function refreshPredictionIfDue(plantId) {
    const plantKey = String(plantId || "");
    if (!plantId || Date.now() - state.monitorLastPredictionAt < 60000 || state.monitorPredictionLoading) return;
    state.monitorLastPredictionAt = Date.now();
    state.monitorPredictionLoading = true;
    PGApi.wateringPrediction(plantId, state.weather).then((prediction) => {
      if (["monitoring", "watering"].includes(state.page) && String(state.activeId) === plantKey) {
        state.wateringPrediction = prediction;
        renderWateringPrediction();
      }
    }).catch(() => {}).finally(() => { state.monitorPredictionLoading = false; });
  }

  function refreshOverviewDetails(plantId) {
    const plantKey = String(plantId || "");
    if (state.overviewSummaryLoading || (state.overviewSummaryPlantId === plantKey && Date.now() - state.overviewLastSummaryAt < 30000)) return;
    state.overviewSummaryPlantId = plantKey;
    state.overviewLastSummaryAt = Date.now();
    state.overviewSummaryLoading = true;
    PGApi.overview(plantId || null, state.weather).then((data) => {
      if (state.page !== "overview" || String(state.activeId || "") !== plantKey) return;
      state.overviewData = data;
      renderOverview({ ...data, latest: state.latest, hardware: state.hardware, score: null });
      if (plantId) {
        PGApi.careEvents(plantId).then((activity) => {
          if (state.page === "overview" && String(state.activeId) === plantKey) renderRecentActivity(activity.items || []);
        }).catch(() => {});
      } else {
        renderRecentActivity([]);
      }
    }).catch(() => {}).finally(() => { state.overviewSummaryLoading = false; });
  }

  function updateCropScheduleLabel() {
    const due = Number(localStorage.getItem(cropDueKey));
    const text = due ? new Date(due).toLocaleString() : "Not scheduled";
    setText("#crop-next-capture", text);
  }

  function scheduleNextCropCapture(dueTime) {
    clearTimeout(state.cropCaptureTimer);
    localStorage.setItem(cropDueKey, String(dueTime));
    updateCropScheduleLabel();
    const waitMs = Math.max(1000, dueTime - Date.now());

    state.cropCaptureTimer = setTimeout(async () => {
      if (!state.cropCameraStream) {
        setText("#camera-state", "Camera stopped · schedule paused");
        return;
      }
      try {
        const photo = await captureCropPhoto();
        await sendCropSnapshot(photo);
      } catch (error) {
        toast(`Scheduled photo could not be saved: ${error.message}`, "error");
      }
      scheduleNextCropCapture(Date.now() + 6 * 60 * 60 * 1000);
    }, waitMs);
  }

  async function startCropCamera() {
    const video = getElement("#crop-camera-video");
    if (!video || !navigator.mediaDevices?.getUserMedia) {
      toast("This browser cannot open a camera. Use HTTPS or choose a browser with camera support.", "error");
      return;
    }
    if (!state.activeId) {
      toast("Select a plant profile before starting crop watch.", "error");
      return;
    }
    try {
      const isMobile = Boolean(navigator.userAgentData?.mobile || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent));
      state.cropCameraStream = await navigator.mediaDevices.getUserMedia({
        video: isMobile ? { facingMode: { ideal: "environment" } } : true,
        audio: false,
      });
      video.srcObject = state.cropCameraStream;
      getElement("#crop-camera-placeholder")?.classList.add("hidden");
      getElement("#start-crop-camera").disabled = true;
      getElement("#stop-crop-camera").disabled = false;
      getElement("#capture-crop-now").disabled = false;
      getElement("#start-crop-loop").disabled = false;
      setText("#camera-state", "Camera is live");
      clearInterval(state.cropCapturePollTimer);
      state.cropCapturePollTimer = setInterval(async () => {
        if (!state.cropCameraStream || !state.activeId) return;
        try {
          const request = await PGApi.nextCropCapture(state.activeId);
          if (request?.id) await sendCropSnapshot(await captureCropPhoto(), request.id);
        } catch (_) { /* Keep the local camera running if the backend is briefly unavailable. */ }
      }, 3000);

      if (localStorage.getItem(cropLoopKey) === "yes") {
        const savedDue = Number(localStorage.getItem(cropDueKey));
        scheduleNextCropCapture(savedDue > 0 ? savedDue : Date.now());
        getElement("#stop-crop-loop").disabled = false;
      }
    } catch (error) {
      toast(`Could not start the camera: ${error.message}`, "error");
    }
  }

  function stopCropCamera() {
    if (state.cropCameraStream) {
      state.cropCameraStream.getTracks().forEach((track) => track.stop());
      state.cropCameraStream = null;
    }
    const video = getElement("#crop-camera-video");
    if (video) video.srcObject = null;
    clearTimeout(state.cropCaptureTimer);
    localStorage.setItem(cropLoopKey, "no");
    getElement("#crop-camera-placeholder")?.classList.remove("hidden");
    setText("#camera-state", "Camera off");
    if (getElement("#start-crop-camera")) getElement("#start-crop-camera").disabled = false;
    if (getElement("#stop-crop-camera")) getElement("#stop-crop-camera").disabled = true;
    if (getElement("#capture-crop-now")) getElement("#capture-crop-now").disabled = false;
    if (getElement("#start-crop-loop")) getElement("#start-crop-loop").disabled = true;
    if (getElement("#stop-crop-loop")) getElement("#stop-crop-loop").disabled = true;
  }

  function startCropLoop() {
    if (!state.cropCameraStream) {
      toast("Start the camera before scheduling photos.", "error");
      return;
    }
    localStorage.setItem(cropLoopKey, "yes");
    const due = Number(localStorage.getItem(cropDueKey)) || Date.now() + 6 * 60 * 60 * 1000;
    scheduleNextCropCapture(due);
    getElement("#stop-crop-loop").disabled = false;
    setText("#camera-state", "Six-hour loop is running");
  }

  function stopCropLoop() {
    clearTimeout(state.cropCaptureTimer);
    state.cropCaptureTimer = null;
    localStorage.setItem(cropLoopKey, "no");
    localStorage.removeItem(cropDueKey);
    updateCropScheduleLabel();
    if (getElement("#stop-crop-loop")) getElement("#stop-crop-loop").disabled = true;
    setText("#camera-state", state.cropCameraStream ? "Camera is live" : "Camera off");
  }

  function captureCropPhoto() {
    const video = getElement("#crop-camera-video");
    if (!video || !video.videoWidth || !video.videoHeight) {
      throw new Error("The camera has not produced a frame yet.");
    }

    const scale = Math.min(1, 2048 / Math.max(video.videoWidth, video.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(video.videoWidth * scale);
    canvas.height = Math.round(video.videoHeight * scale);
    canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);

    return new Promise((resolve, reject) => {
      canvas.toBlob((blob) => {
        if (!blob) {
          reject(new Error("The browser could not create a photo."));
          return;
        }
        resolve(new File([blob], `crop-${Date.now()}.jpg`, { type: "image/jpeg" }));
      }, "image/jpeg", 0.88);
    });
  }

  async function sendCropSnapshot(photo, captureRequestId = "") {
    if (!state.activeId) {
      toast("Select a plant profile before saving a photo.", "error");
      return;
    }
    const result = await withLoading(
      "Saving crop photo and checking for visible issues",
      () => PGApi.captureCropSnapshot(state.activeId, photo, state.weather, captureRequestId),
      "Saving the photo and asking the local backend to assess it with this plant's recent context.",
    );
    const severity = result.assessment?.severity || "none";
    toast(severity === "major" ? "Major crop alert recorded." : severity === "minor" ? "Minor crop issue recorded." : "Crop photo and assessment saved.");
    await refreshCropWatch();
    return result;
  }

  async function acknowledgeVisibleCropAlert(button) {
    const alertId = Number(button?.dataset.alertId);
    if (!alertId) return;
    try {
      await PGApi.acknowledgeCropAlert(alertId);
      toast("Crop alert acknowledged.");
      await refreshCropWatch();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  async function refreshAll() {
    if (!PGApi.connected()) {
      showCachedDashboard();
      return;
    }
    if (state.refreshing) return;
    state.refreshing = true;
    try {
      const needsReadings = ["overview", "monitoring", "fire"].includes(state.page);
      const [status, profiles] = await Promise.all([PGApi.status(), PGApi.profiles()]);
      state.hardware = status.hardware || {};
      const previousPlantId = state.activeId;
      state.profiles = profiles.items || [];
      populateProfiles();
      if (previousPlantId !== state.activeId) localStorage.setItem("pg_active_plant", state.activeId);
      const plantChanged = previousPlantId !== state.activeId;
      if (plantChanged) {
        state.monitorLoadedPlantId = null;
        state.monitorHistoryReady = false;
        state.monitorHistoryRetryAt = 0;
        state.monitorLastReadingId = 0;
        state.monitorLastReplayAt = 0;
        state.monitorLastPredictionAt = 0;
        state.monitorLastCropWatchAt = 0;
        state.monitorDetailsSignature = "";
        state.monitorChartSignature = "";
        state.lastTableSignature = "";
      }
      if (state.activeProfileSyncedId !== state.activeId && PGApi.authorized()) {
        try {
          await PGApi.setActiveProfile(state.activeId);
          state.activeProfileSyncedId = state.activeId;
        } catch (_) {
          state.activeProfileSyncedId = null;
        }
      }
      const monitorNeedsInitial = state.page === "monitoring" && state.monitorLoadedPlantId !== state.activeId;
      const readingLimit = state.page === "monitoring" ? 300 : state.page === "overview" ? 1 : 300;
      const afterId = state.page === "monitoring" && !monitorNeedsInitial ? state.monitorLastReadingId : 0;
      const readings = await (
        needsReadings
          ? PGApi.readings(readingLimit, state.activeId, afterId)
          : state.activeId
            ? PGApi.readings(1, state.activeId)
            : Promise.resolve({ items: [] })
      );
      const newReadings = readings.items || [];
      if (state.page === "monitoring") {
        if (monitorNeedsInitial) state.readings = newReadings;
        else if (newReadings.length) state.readings = [...state.readings, ...newReadings].slice(-10000);
        state.monitorLoadedPlantId = state.activeId;
        state.monitorLastReadingId = state.readings.reduce((lastId, reading) => Math.max(lastId, Number(reading.id) || 0), state.monitorLastReadingId);
      } else {
        state.readings = newReadings;
      }
      state.latest = state.readings.at(-1) || (state.activeId ? {} : status.latest) || {};

      if (state.page === "overview") {
        renderOverview({ ...(state.overviewData || {}), latest: state.latest, hardware: state.hardware, score: null });
        if (state.activeId) refreshOverviewDetails(state.activeId);
        else renderRecentActivity([]);
      }
      if (["overview", "monitoring"].includes(state.page)) renderMetrics();
      if (state.page === "watering") refreshPredictionIfDue(state.activeId);
      if (state.page === "settings") {
        state.architectureMetrics = await PGApi.architectureMetrics(state.activeId).catch(() => null);
        renderArchitectureMetrics();
      }
      if (state.page === "monitoring") {
        renderMonitorDetails();
        drawCharts();
        renderReadingsTable();
        renderIncidentReplay();
        if (!state.monitorHistoryReady) loadMonitorHistory(state.activeId);
        refreshMonitoringExtras(state.activeId);
      }
      if (state.page === "fire") renderFireStatus();
      setStatus(true, state.hardware.arduino_connected ? "Arduino logger online" : "API connected · logger offline");
      localStorage.setItem("pg_cached_dashboard", JSON.stringify({
        latest: state.latest,
        readings: state.readings.slice(-300),
        hardware: state.hardware,
        profiles: state.profiles,
        incidentReplay: state.incidentReplay,
        overviewData: state.overviewData,
        savedAt: Date.now(),
      }));
    } catch (error) {
      showCachedDashboard(error.message);
      const connectionResult = getElement("#connection-result");
      if (connectionResult && /401|403/.test(error.message)) connectionResult.className = "connection-result error";
    } finally {
      state.refreshing = false;
    }
  }

  function showCachedDashboard(reason = "Local connection is unavailable") {
    let saved;
    try {
      saved = JSON.parse(localStorage.getItem("pg_cached_dashboard") || "null");
    } catch (_) {
      saved = null;
    }
    setStatus(false, "Offline · showing the last saved readings");
    if (!saved) return;

    state.latest = saved.latest || {};
    state.readings = saved.readings || [];
    state.hardware = saved.hardware || {};
    state.profiles = saved.profiles || [];
    state.incidentReplay = saved.incidentReplay || null;
    state.overviewData = saved.overviewData || null;
    populateProfiles();
    renderMetrics();

    if (state.page === "overview") {
      const cachedOverview = state.overviewData || {};
      renderOverview({ ...cachedOverview, latest: state.latest, hardware: state.hardware });
    }
    if (state.page === "monitoring") {
      renderMonitorDetails();
      drawCharts();
      renderReadingsTable();
      renderIncidentReplay();
      renderCropAlertBanner(null);
    }
    setText("#camera-state", "Local backend unavailable");
    if (reason) document.body.dataset.connectionMessage = `Offline · showing the last saved readings. ${reason}`;
  }

  async function refreshHardware() {
    if (!PGApi.connected() || state.page !== "watering") return;
    const data = await PGApi.hardware();
    const previousAutoStatus = state.hardware?.auto_status;
    state.hardware = data.state || {};
    const hardwareState = state.hardware;
    if (hardwareState.auto_status === "PUMP_MAY_NOT_BE_WORKING" && previousAutoStatus !== hardwareState.auto_status) {
      toast("Moisture stayed dry after three hourly retries. Check the pump and water path.", "error", "Pump may not be working");
    }
    const pumpIsReady =
      hardwareState.arduino_connected &&
      hardwareState.pump_connected === true &&
      hardwareState.mode === "PLANT_CARE";
    getElement("#hardware-badge").textContent = hardwareState.arduino_connected
      ? "ARDUINO ONLINE"
      : "BRIDGE OFFLINE";
    getElement("#hardware-badge").classList.toggle("online", !!hardwareState.arduino_connected);
    getElement("#hw-arduino").textContent = hardwareState.arduino_connected ? "ONLINE" : "OFFLINE";
    getElement("#hw-pump").textContent =
      hardwareState.pump_connected === true
        ? "CONFIGURED ON"
        : hardwareState.pump_connected === false
          ? "DISCONNECTED"
          : "UNKNOWN";
    getElement("#hw-mode").textContent = hardwareState.mode || "UNKNOWN";
    const pumpState = hardwareState.pump_status || "UNKNOWN";
    getElement("#hw-pump-state").textContent = pumpState === "MAX_RUNTIME_REACHED"
      ? "PULSE COMPLETE"
      : pumpState.replaceAll("_", " ");
    getElement("#hw-auto").textContent = hardwareState.auto_enabled ? "ON" : "OFF";
    const autoStatus = hardwareState.auto_status || "UNKNOWN";
    setText("#auto-retry-status", autoStatus === "PUMP_MAY_NOT_BE_WORKING"
      ? "Moisture did not respond after three hourly retries. Check the pump, water supply, tubing, and probe."
      : autoStatus === "RETRYING"
        ? "Soil is still reading dry. Automatic watering retry started."
        : autoStatus === "MOISTURE_RESPONDED"
          ? "Moisture reading responded; hourly retry count reset."
          : "If soil stays dry, automation checks hourly and retries up to three times.");
    getElement("#hw-moisture").textContent = formatValue(hardwareState.moisture_raw);
    getElement("#water-now").disabled = !pumpIsReady;
    getElement("#stop-pump").disabled = !hardwareState.arduino_connected;
    getElement("#mode-care").disabled = !hardwareState.arduino_connected;
    getElement("#mode-collection").disabled = !hardwareState.arduino_connected;
    getElement("#auto-enable").disabled = !(
      pumpIsReady &&
      getElement("#auto-confirm").checked &&
      Number(getElement("#auto-threshold").value) >= 1 &&
      Number(getElement("#auto-threshold").value) <= 989 &&
      !hardwareState.auto_enabled
    );
    getElement("#auto-disable").disabled = !(hardwareState.arduino_connected && hardwareState.auto_enabled);
    getElement("#pump-ready-note").textContent = !hardwareState.arduino_connected
      ? "Start python main.py and confirm Arduino connection."
      : hardwareState.pump_connected !== true
        ? "Arduino has not confirmed PUMP_CONNECTED = true. Verify the low-voltage hardware first."
        : hardwareState.mode !== "PLANT_CARE"
          ? "Switch to Plant Care Mode to enable supervised watering."
          : "Ready for a supervised 1-second pulse. Confirm the plant needs water first.";
    getElement("#command-table").innerHTML = data.commands?.length
      ? data.commands
          .map((command) =>
            `<tr><td>${command.id}</td><td>${escapeHtml(command.command)}</td><td>${escapeHtml(command.status)}</td><td>${escapeHtml(command.result || "—")}</td><td>${escapeHtml(formatDateTime(command.created_at))}</td></tr>`,
          )
          .join("")
      : '<tr><td colspan="5" class="empty-cell">No commands queued.</td></tr>';
  }
  function renderProfiles() {
    const profileList = getElement("#profile-list");
    if (!profileList) return;
    if (state.profiles.length) {
      profileList.innerHTML = state.profiles.map((profile) =>
        `<button class="profile-list-item ${String(profile.id) === String(state.activeId) ? "selected" : ""}" data-profile-select="${profile.id}"><span class="profile-avatar"><i data-lucide="sprout"></i></span><span><b>${escapeHtml(profile.name)}</b><small>${escapeHtml(profile.species || "Species not recorded")} · ID ${profile.id}</small></span><i data-lucide="chevron-right"></i></button>`,
      ).join("");
    } else {
      profileList.innerHTML = '<div class="empty-line">No plant profiles yet. Create your first one.</div>';
    }
    refreshIcons();
  }

  function fillProfileForm(profile = null) {
    if (!getElement("#profile-form")) return;
    getElement("#profile-id").value = profile?.id || "";
    getElement("#profile-form-title").textContent = profile
      ? "Edit plant profile"
      : "Create a profile";
    const map = {
      name: "profile-name",
      species: "profile-species",
      location: "profile-location",
      notes: "profile-notes",
      moisture_min: "profile-moisture-min",
      moisture_max: "profile-moisture-max",
      light_min: "profile-light-min",
      light_max: "profile-light-max",
      temperature_min: "profile-temperature-min",
      temperature_max: "profile-temperature-max",
      humidity_min: "profile-humidity-min",
      humidity_max: "profile-humidity-max",
      watering_threshold_percent: "profile-watering-threshold",
      watering_threshold_cold: "profile-watering-cold",
      watering_threshold_hot: "profile-watering-hot",
      watering_modifier_max: "profile-watering-modifier",
    };
    Object.entries(map).forEach(([fieldName, elementId]) => {
      getElement(`#${elementId}`).value = profile?.[fieldName] ?? "";
    });
  }
  function profilePayload() {
    const readNumberField = (elementId) => {
      const fieldValue = getElement(`#${elementId}`).value.trim();
      return fieldValue === "" ? null : Number(fieldValue);
    };
    return {
      name: getElement("#profile-name").value.trim(),
      species: getElement("#profile-species").value.trim(),
      location: getElement("#profile-location").value.trim(),
      notes: getElement("#profile-notes").value.trim(),
      moisture_min: readNumberField("profile-moisture-min"),
      moisture_max: readNumberField("profile-moisture-max"),
      light_min: readNumberField("profile-light-min"),
      light_max: readNumberField("profile-light-max"),
      temperature_min: readNumberField("profile-temperature-min"),
      temperature_max: readNumberField("profile-temperature-max"),
      humidity_min: readNumberField("profile-humidity-min"),
      humidity_max: readNumberField("profile-humidity-max"),
      watering_threshold_percent: readNumberField("profile-watering-threshold") ?? 30,
      watering_temp_min: readNumberField("profile-temperature-min"),
      watering_temp_max: readNumberField("profile-temperature-max"),
      watering_threshold_cold: readNumberField("profile-watering-cold"),
      watering_threshold_hot: readNumberField("profile-watering-hot"),
      watering_modifier_max: readNumberField("profile-watering-modifier") ?? 1.25,
    };
  }
  async function renderPassport() {
    if (!getElement("#passport-sheet") || !state.activeId) return;
    const passportData = await PGApi.passport(state.activeId, state.weather);
    const plantProfile = passportData.profile;
    const latestReadings = passportData.latest_readings_raw || {};
    const suitability = passportData.environmental_suitability;
    getElement("#passport-name").textContent = plantProfile.name;
    getElement("#passport-species").textContent = plantProfile.species || "Species not recorded";
    getElement("#passport-id").textContent = `PG-${String(plantProfile.id).padStart(4, "0")}`;
    getElement("#passport-location").textContent = plantProfile.location || "Not recorded";
    getElement("#passport-last-seen").textContent = formatDateTime(latestReadings.timestamp);
    setText("#passport-csv",plantProfile.selected_csv||"No file selected");
    getElement("#passport-moisture").textContent = formatValue(latestReadings.moisture);
    getElement("#passport-light").textContent = formatValue(latestReadings.light);
    getElement("#passport-temp").textContent = state.weather
      ? `${state.weather.temperature_c} °C · outdoor`
      : "Not fetched";
    getElement("#passport-humidity").textContent = state.weather
      ? `${state.weather.humidity_percent}% · outdoor`
      : "Not fetched";
    getElement("#passport-score").textContent = suitability?.score ?? "—";
    getElement("#passport-score-copy").textContent =
      suitability?.explanation || "Configure care targets and readings to calculate a score.";

    const careTargets = [
      { label: "Moisture ADC", minimum: "moisture_min", maximum: "moisture_max", unit: "" },
      { label: "Light ADC", minimum: "light_min", maximum: "light_max", unit: "" },
      { label: "Temperature", minimum: "temperature_min", maximum: "temperature_max", unit: "°C" },
      { label: "Humidity", minimum: "humidity_min", maximum: "humidity_max", unit: "%" },
    ];
    const configuredTargets = careTargets.filter((target) =>
      plantProfile[target.minimum] != null && plantProfile[target.maximum] != null,
    );
    getElement("#passport-target-list").innerHTML = configuredTargets.length
      ? configuredTargets.map((target) =>
          `<div class="target-chip"><span>${target.label}</span><b>${plantProfile[target.minimum]} – ${plantProfile[target.maximum]} ${target.unit}</b></div>`,
        ).join("")
      : '<span class="empty-line">No target ranges configured.</span>';
    const openAlert = (passportData.crop_alerts || []).find((alert) => alert.status === "active");
    setText("#passport-crop-alert", openAlert
      ? `${openAlert.severity.toUpperCase()} · ${openAlert.summary}`
      : "No open crop alerts.");
    const cropHistory = getElement("#passport-crop-history");
    const snapshots = passportData.crop_snapshots || [];
    if (cropHistory) {
      cropHistory.innerHTML = snapshots.length
        ? snapshots.slice(0, 4).map((snapshot) => {
            const assessment = snapshot.assessment || {};
            return `<div class="passport-crop-row"><img id="passport-crop-${snapshot.id}" alt="Crop photo ${formatDateTime(snapshot.timestamp)}"/><div><b>${escapeHtml((snapshot.severity || "none").toUpperCase())} · ${escapeHtml(assessment.condition || "Visual review")}</b><small>${escapeHtml(formatDateTime(snapshot.timestamp))}</small><p>${escapeHtml(assessment.confidence_note || "Review the photo directly.")}</p></div></div>`;
          }).join("")
        : '<p class="empty-line">No saved camera snapshots for this plant.</p>';
      snapshots.slice(0, 4).forEach(async (snapshot) => {
        try {
          const url = await PGApi.cropSnapshotImage(snapshot.id);
          const image = getElement(`#passport-crop-${snapshot.id}`);
          if (image) image.src = url;
        } catch (_) {}
      });
    }
    state.passportData = passportData;
  }

  async function loadHistory() {
    if (!getElement("#case-history")) return;
    if (!state.activeId) {
      getElement("#case-history").innerHTML = '<div class="empty-line">Select a plant profile to view its case history.</div>';
      state.saplocareDueTime = null;
      setText("#saplocare-last-analysis", "Not available");
      updateSaplocareReminder();
      return;
    }
    const data = await PGApi.history(state.activeId);
    const items = data.items || [];
    state.phytocareHistory = items;
    const latestPhotoAnalysis = items.find((item) => item.assessment_type === "phytocare_scan") || null;
    setText("#saplocare-last-analysis", latestPhotoAnalysis ? formatDateTime(latestPhotoAnalysis.timestamp) : "Not available");
    state.saplocareDueTime = latestPhotoAnalysis?.timestamp
      ? parseDateTime(latestPhotoAnalysis.timestamp).getTime() + 6 * 60 * 60 * 1000
      : null;
    updateSaplocareReminder();

    getElement("#case-history").innerHTML = items.length
      ? `<div class="table-scroll"><table class="saplocare-history-table"><thead><tr><th>Date &amp; time</th><th>Analysis</th><th>Record</th></tr></thead><tbody>${items.map((item) => {
          const analysisType = escapeHtml((item.assessment_type || "assessment").replaceAll("_", " "));
          const timestamp = escapeHtml(formatDateTime(item.timestamp));
          const result = escapeHtml(item.result || "No text result was stored.");
          return `<tr><td>${timestamp}</td><td>${analysisType}</td><td><details><summary>View findings</summary><p>${result}</p><small>Assessment text stored · original photo not retained by this backend</small></details></td></tr>`;
        }).join("")}</tbody></table></div>`
      : '<div class="empty-line">No Saplocare cases have been saved for this plant yet.</div>';
  }

  function updateSaplocareReminder() {
    if (!getElement("#saplocare-next-analysis")) return;
    if (!state.saplocareDueTime) {
      setText("#saplocare-next-analysis", "No saved photo analysis yet. Upload a plant photograph to begin the monitoring cycle.");
      setText("#saplocare-monitor-status", "WAITING FOR PHOTO");
      return;
    }
    const timeRemaining = state.saplocareDueTime - Date.now();
    if (timeRemaining > 0) {
      setText("#saplocare-next-analysis", `Next photo analysis due around ${formatDateTime(new Date(state.saplocareDueTime))}.`);
      setText("#saplocare-monitor-status", "WITHIN 6-HOUR WINDOW");
    } else {
      setText("#saplocare-next-analysis", "Six hours have passed. Upload a new plant photograph to continue monitoring.");
      setText("#saplocare-monitor-status", "NEW PHOTO DUE");
    }
  }

  async function loadCareTimeline() {
    if (!getElement("#care-timeline") || !state.activeId) return;
    const data = await PGApi.careEvents(state.activeId);
    const items = data.items || [];
    getElement("#care-timeline").innerHTML = items.length
      ? items
          .map(
            (e) =>
              `<div class="timeline-entry"><span><i data-lucide="sprout"></i></span><div><b>${escapeHtml(e.event_type)}</b><p>${escapeHtml(e.notes || "No additional notes")}</p><small>${escapeHtml(formatDateTime(e.timestamp))}</small></div></div>`,
          )
          .join("")
      : '<div class="empty-line">No care events recorded yet.</div>';
    refreshIcons();
  }
  async function loadAiTools() {
    if (!getElement("#anomaly-list")) return;
    const anomalies = await PGApi.anomalies();
    const items = anomalies.items || [];
    getElement("#anomaly-count").innerHTML = `${items.length}<small> findings</small>`;
    getElement("#anomaly-list").innerHTML = items.length
      ? items.slice(-8).reverse().map((item) =>
          `<div class="anomaly-item"><i></i><div><p>${escapeHtml(item.message)}</p><small>${escapeHtml(item.sensor)} · ${escapeHtml(formatDateTime(item.timestamp))}</small></div></div>`
        ).join("")
      : '<div class="empty-line">No anomalies detected in the inspected history.</div>';
  }

  async function doCommand(action, extra = {}) {
    try {
      const result = await PGApi.command({ action, ...extra });
      toast(`Command #${result.command_id} queued: ${result.command}`);
      await refreshHardware();
    } catch (error) {
      toast(error.message, "error", "Command not sent");
    }
  }
  function filePreview(input, target, button) {
    if (!input) return;
    input.addEventListener("change", () => {
      const file = input.files?.[0];
      if (button) button.disabled = !file;
      if (target) {
        const holder = getElement(target);
        holder.innerHTML = "";
        if (file) {
          const img = document.createElement("img");
          img.src = URL.createObjectURL(file);
          img.alt = "Selected plant photograph";
          holder.append(img);
          holder.classList.add("show");
        } else holder.classList.remove("show");
      }
    });
  }
  function showResult(card, target, text) {
    getElement(target).textContent = text || "No displayable result was returned.";
    getElement(card).classList.remove("hidden");
  }
  function doctorTab(name) {
    getElements(".doctor-tab").forEach((b) =>
      b.classList.toggle("active", b.dataset.doctorTab === name),
    );
    ["scan", "compare", "rescue", "history"].forEach((n) =>
      getElement(`#doctor-${n}`).classList.toggle("hidden", n !== name),
    );
  }
  function appendChat(role, text) {
    const item = document.createElement("div");
    item.className = `chat-message ${role === "user" ? "user-message" : "assistant-message"}`;
    const avatar = document.createElement("span");
    avatar.className = "chat-avatar";
    avatar.innerHTML = role === "user" ? "You" : '<i data-lucide="sprout"></i>';
    const body = document.createElement("div");
    const small = document.createElement("small");
    small.textContent = role === "user" ? "YOU" : "HELPER · ASSISTANT";
    const p = document.createElement("p");
    p.textContent = text;
    body.append(small, p);
    item.append(avatar, body);
    getElement("#chat-window").append(item);
    getElement("#chat-window").scrollTop = getElement("#chat-window").scrollHeight;
    refreshIcons();
  }

  // Navigation uses normal links. Dropdowns only reveal their own menu.
  getElements(".nav-dropdown-button").forEach((button) => {
    button.addEventListener("click", () => {
      const dropdown = button.closest(".nav-dropdown");
      dropdown.classList.toggle("open");
    });
  });
  getElement("#menu-toggle")?.addEventListener("click", () => getElement("#site-nav").classList.toggle("open"));
  getElements("#site-nav a[href]").forEach((link) => link.addEventListener("click", () => getElement("#site-nav").classList.remove("open")));
  getElement("#monitor-period")?.addEventListener("change", () => {
    renderMonitorDetails();
    drawCharts();
  });
  getElement("#active-plant")?.addEventListener("change", async (e) => {
    state.activeId = e.target.value;
    state.autoThresholdManuallyEdited = false;
    localStorage.setItem("pg_active_plant", state.activeId);
    const scanButton = getElement("#run-scan");
    if (scanButton) scanButton.disabled = !(getElement("#scan-photo")?.files[0] && state.activeId);
    const compareButton = getElement("#compare-photos");
    if (compareButton) compareButton.disabled = !(
      getElement("#before-photo")?.files[0] &&
      getElement("#after-photo")?.files[0] &&
      state.activeId
    );
    if(PGApi.authorized()) {try{await PGApi.setActiveProfile(state.activeId);state.activeProfileSyncedId=state.activeId;}catch(error){toast(error.message,"error");}}
    await refreshAll();
    if (state.page === "plants") fillProfileForm(getActivePlant());
    if (state.page === "phytocare") loadHistory().catch(() => {});
    if (state.page === "ai-hub") {
      loadCareTimeline().catch(() => {});
      loadAiTools().catch(() => {});
    }
    if (state.page === "passport") renderPassport().catch(() => {});
  });
  getElement("#refresh-data")?.addEventListener("click", () =>
    refreshAll().then(() => toast("Readings refreshed.")),
  );
  getElement("#generate-summary")?.addEventListener("click", async () => {
    try {
      const d = await withLoading(
        "Preparing a plant activity summary",
        () => PGApi.changeSummary(state.activeId || 0),
        "Reviewing recent sensor readings, care notes and data-quality flags.",
      );
      getElement("#change-summary-result").textContent =
        d.result || "No summary returned.";
      getElement("#change-summary-result").classList.remove("hidden");
    } catch (_) {}
  });
  getElement("#fetch-weather")?.addEventListener("click", async () => {
    try {
      const data = await withLoading("Fetching local weather", () => PGApi.weather(), "Retrieving the current external weather snapshot.");
      state.weather = data;
      localStorage.setItem("pg_weather", JSON.stringify(data));
      renderMetrics();
      toast("Outdoor weather updated.");
    } catch (e) {
      toast(e.message, "error", "Weather unavailable");
    }
  });
  getElement("#export-csv")?.addEventListener("click", () => {
    if (!state.readings.length) {
      toast("There are no readings to export.", "error");
      return;
    }
    const columnNames = ["timestamp", "moisture", "light", "ir"];
    const csvLines = [
      columnNames.join(","),
      ...state.readings.map((reading) =>
        columnNames.map((columnName) => JSON.stringify(reading[columnName] ?? "")).join(","),
      ),
    ];
    const downloadLink = document.createElement("a");
    downloadLink.href = URL.createObjectURL(
      new Blob([csvLines.join("\n")], { type: "text/csv" }),
    );
    downloadLink.download = "saploguard_readings.csv";
    downloadLink.click();
    URL.revokeObjectURL(downloadLink.href);
  });
  getElement("#profile-csv-new")?.addEventListener("click", async () => {
    try {
      await setProfileCsv("new.csv");
    } catch (error) {
      toast(error.message, "error");
    }
  });
  const csvSelectors = [
    getElement("#profile-csv-select"),
    getElement("#monitor-csv-select"),
  ].filter(Boolean);
  csvSelectors.forEach((select) => {
    select.addEventListener("change", async () => {
      if (!select.value) return;

      try {
        await setProfileCsv(select.value);
      } catch (error) {
        const isAnotherPlantFile = error.message.includes("belongs to another plant");
        const userConfirmed = isAnotherPlantFile && window.confirm(
          `${error.message}\n\nLink this file to the selected profile?`,
        );

        if (userConfirmed) {
          try {
            await setProfileCsv(select.value, true);
          } catch (linkError) {
            toast(linkError.message, "error");
          }
        } else {
          toast(error.message, "error");
        }

        loadProfileCsv().catch(() => {});
      }
    });
  });

  async function downloadSelectedProfileCsv() {
    if (!state.activeId) {
      toast("Select a plant profile first.", "error");
      return;
    }

    try {
      const download = await PGApi.downloadProfileCsv(state.activeId);
      const url = URL.createObjectURL(download.blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = download.filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch (error) {
      toast(error.message, "error");
    }
  }
  getElement("#monitor-csv-download")?.addEventListener("click",downloadSelectedProfileCsv);
  getElement("#profile-csv-download")?.addEventListener("click",downloadSelectedProfileCsv);
  getElement("#toggle-csv-view")?.addEventListener("click", () => {
    const viewer = getElement("#csv-data-panel");
    if (!viewer) return;
    viewer.open = !viewer.open;
    if (viewer.open) viewer.scrollIntoView({ behavior: "smooth", block: "nearest" });
  });

  async function applyWateringSuggestion(threshold = null) {
    if (!state.activeId || !state.wateringPrediction) {
      toast("Select a plant profile to use a watering suggestion.", "error");
      return;
    }

    try {
      const decision = threshold == null ? "ML suggestion accepted" : "Manual threshold override";
      const appliedPercent = threshold ?? state.wateringPrediction.suggested_threshold_percent;
      await PGApi.applyWateringPrediction(state.activeId, appliedPercent, decision);
      state.autoThresholdManuallyEdited = false;
      const profile = getActivePlant();
      const rawAdc = moisturePercentToRawAdc(appliedPercent, profile);
      const adcInput = getElement("#auto-threshold");
      const adcNote = getElement("#auto-threshold-note");
      if (rawAdc != null && adcInput) {
        adcInput.value = String(rawAdc);
        if (adcNote) adcNote.textContent = state.hardware?.auto_enabled
          ? `Saved ${appliedPercent}% (ADC ${rawAdc}). Auto-watering is already on; disable and re-enable it to send the new threshold.`
          : `Saved ${appliedPercent}%. Converted to ADC ${rawAdc}; confirm calibration and enable auto-watering to send it.`;
      } else if (adcNote) {
        adcNote.textContent = "Threshold saved. Set wet and dry ADC calibration in the plant profile before enabling auto-watering.";
      }
      toast(rawAdc == null
        ? "Threshold saved to the profile. Add wet/dry ADC calibration to use it for auto-watering."
        : state.hardware?.auto_enabled
          ? "Threshold saved. Disable and re-enable auto-watering to send it to the Arduino."
          : "Threshold saved and converted. Confirm calibration, then enable auto-watering to send it to the Arduino.");
      await refreshAll();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  getElement("#apply-moisture-suggestion")?.addEventListener("click", applyWateringSuggestion);
  getElement("#apply-moisture-suggestion-watering")?.addEventListener("click", applyWateringSuggestion);
  getElement("#save-manual-watering-threshold")?.addEventListener("click", () => {
    const value = Number(getElement("#watering-manual-threshold")?.value);
    if (!Number.isFinite(value) || value < 5 || value > 90) {
      toast("Enter a manual moisture threshold from 5% to 90%.", "error");
      return;
    }
    applyWateringSuggestion(value);
  });
  getElement("#new-profile-btn")?.addEventListener("click", () => {
    fillProfileForm();
    getElement("#profile-form-panel").scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  });
  getElement("#clear-profile")?.addEventListener("click", () => fillProfileForm());
  getElement("#profile-list")?.addEventListener("click", (e) => {
    const button = e.target.closest("[data-profile-select]");
    if (!button) return;
    const p = state.profiles.find(
      (x) => String(x.id) === button.dataset.profileSelect,
    );
    state.activeId = String(p.id);
    localStorage.setItem("pg_active_plant", state.activeId);
    getElement("#active-plant").value = state.activeId;
    fillProfileForm(p);
    renderProfiles();
    refreshAll();
  });
  getElement("#profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const data = profilePayload();
      const id = getElement("#profile-id").value;
      const result = await withLoading("Saving plant profile", () =>
        id ? PGApi.updateProfile(id, data) : PGApi.createProfile(data),
      );
      const saved = result.item;
      await refreshAll();
      if (saved) {
        state.activeId = String(saved.id);
        localStorage.setItem("pg_active_plant", state.activeId);
        getElement("#active-plant").value = state.activeId;
        if(PGApi.authorized()){await PGApi.setActiveProfile(state.activeId);state.activeProfileSyncedId=state.activeId;}
      }
      fillProfileForm();
      toast("Plant profile saved.");
    } catch (error) {
      /* toast is handled by withLoading for API calls */
    }
  });
  filePreview(getElement("#profile-photo"), null, getElement("#detect-profile"));
  getElement("#detect-profile")?.addEventListener("click", async () => {
    const file = getElement("#profile-photo").files[0];
    if (!file) return;
    try {
      const data = await withLoading(
        "Identifying your plant",
        () => PGApi.detectProfile(file),
        "Gemini is examining the photograph and suggesting horticultural ranges.",
      );
      const s = data.suggestions || {};
      if (s.error) throw new Error(s.error);
      const fields = {
        species: "profile-species",
        notes: "profile-notes",
        temperature_min: "profile-temperature-min",
        temperature_max: "profile-temperature-max",
        humidity_min: "profile-humidity-min",
        humidity_max: "profile-humidity-max",
      };
      Object.entries(fields).forEach(([key, id]) => {
        if (s[key] != null) getElement(`#${id}`).value = s[key];
      });
      toast("Suggestions filled in. Review every value before saving.");
    } catch (e) {
      toast(e.message, "error", "AI profile detection failed");
    }
  });

  // Connection settings
  const apiUrlField = getElement("#api-url");
  const apiTokenField = getElement("#api-token");
  if (apiUrlField) apiUrlField.value = PGApi.base();
  if (apiTokenField) apiTokenField.value = PGApi.token();
  getElement("#connection-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const url = getElement("#api-url").value.trim();
    const token = getElement("#api-token").value.trim();
    if (!url || !token) return;
    PGApi.setConnection(url, token);
    getElement("#connection-result").className = "connection-result";
    getElement("#connection-result").innerHTML =
      '<i data-lucide="loader-circle"></i><span>Checking the backend and validating your access token…</span>';
    refreshIcons();
    try {
      await PGApi.status();
      getElement("#connection-result").className = "connection-result connected";
      getElement("#connection-result").innerHTML =
        `<i data-lucide="check-circle-2"></i><span>Connected. Read-only live data is available. ${PGApi.authorized() ? "Operator actions are unlocked." : "Add an operator token to enable AI and controls."}</span>`;
      toast("Local backend connected.");
      await refreshAll();
    } catch (error) {
      getElement("#connection-result").className = "connection-result error";
      getElement("#connection-result").innerHTML =
        `<i data-lucide="alert-circle"></i><span>${escapeHtml(error.message)}</span>`;
      setStatus(false);
    }
    refreshIcons();
  });
  getElement("#disconnect-api")?.addEventListener("click", () => {
    PGApi.clearConnection();
    getElement("#api-token").value = "";
    setStatus(false);
    getElement("#connection-result").className = "connection-result";
    getElement("#connection-result").innerHTML =
      '<i data-lucide="info"></i><span>Disconnected from the local backend.</span>';
    toast("Backend disconnected.");
    refreshIcons();
  });
  getElement("#copy-deploy")?.addEventListener("click", () => {
    const text =
      "Vercel project root: frontend/\nBuild command: none\nOutput directory: .\nAdd your Vercel origin to PHYTOGUARD_ALLOWED_ORIGINS in the laptop .env. Keep PHYTOGUARD_API_TOKEN private. Start python main.py and uvicorn backend.api:app --host 127.0.0.1 --port 8000. Use an authenticated HTTPS tunnel; do not expose port 8000 directly.";
    navigator.clipboard
      ?.writeText(text)
      .then(() => toast("Deployment notes copied."))
      .catch(() => toast(text));
  });

  // Watering commands and safeguards
  getElement("#mode-care")?.addEventListener("click", () => doCommand("care"));
  getElement("#mode-collection")?.addEventListener("click", () =>
    doCommand("collection"),
  );
  getElement("#water-now")?.addEventListener("click", () => {
    if (
      confirm(
        "Send a supervised 1-second watering pulse? Confirm that the plant actually needs water.",
      )
    )
      doCommand("water");
  });
  getElement("#stop-pump")?.addEventListener("click", () => doCommand("stop"));
  getElement("#auto-threshold")?.addEventListener("input", () => {
    state.autoThresholdManuallyEdited = true;
    setText("#auto-threshold-note", "Using your manually entered raw ADC threshold. Confirm it was calibrated for this probe and pot.");
    refreshHardware().catch(() => {});
  });
  getElement("#auto-confirm")?.addEventListener("change", () =>
    refreshHardware().catch(() => {}),
  );
  getElement("#auto-enable")?.addEventListener("click", () => {
    if (
      confirm(
        "Enable automatic watering using this calibrated threshold? Keep the probe fixed in the soil and supervise operation.",
      )
    )
      doCommand("auto_on", {
        threshold: Number(getElement("#auto-threshold").value),
        calibrated: getElement("#auto-confirm").checked,
      });
  });
  getElement("#auto-disable")?.addEventListener("click", () => doCommand("auto_off"));

  // PHYTOCARE and identification uploads
  filePreview(getElement("#scan-photo"), "#scan-preview", getElement("#run-scan"));
  filePreview(getElement("#identify-photo"), "#identify-preview", getElement("#identify-plant"));
  const identificationResult = getElement("#identify-result");
  const chatWindow = getElement("#chat-window");
  if (identificationResult && chatWindow) {
    chatWindow.append(identificationResult);
  }

  const imageChoice = getElement("#image-choice");
  getElement("#image-attach")?.addEventListener("click", () => {
    const isPhoneOrTablet = Boolean(
      navigator.userAgentData?.mobile || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent),
    );

    if (isPhoneOrTablet) {
      imageChoice?.classList.toggle("hidden");
    } else {
      getElement("#identify-photo")?.click();
    }
  });
  getElement("#choose-camera")?.addEventListener("click", () => {
    imageChoice?.classList.add("hidden");
    getElement("#identify-camera")?.click();
  });
  getElement("#choose-file")?.addEventListener("click", () => {
    imageChoice?.classList.add("hidden");
    getElement("#identify-photo")?.click();
  });

  const imageInputs = [
    getElement("#identify-photo"),
    getElement("#identify-camera"),
  ].filter(Boolean);
  imageInputs.forEach((input) => {
    input.addEventListener("change", () => {
      if (!input.files || !input.files[0]) return;

      if (input.id === "identify-camera") {
        const fileTransfer = new DataTransfer();
        fileTransfer.items.add(input.files[0]);
        getElement("#identify-photo").files = fileTransfer.files;
      }

      getElement("#identify-plant")?.click();
    });
  });
  getElement("#scan-photo")?.addEventListener(
    "change",
    () =>
      (getElement("#run-scan").disabled = !(
        getElement("#scan-photo").files[0] && state.activeId
      )),
  );
  getElements(".doctor-tab").forEach((b) =>
    b.addEventListener("click", () => doctorTab(b.dataset.doctorTab)),
  );
  getElement("#run-scan")?.addEventListener("click", async () => {
    const file = getElement("#scan-photo").files[0];
    if (!file || !state.activeId) {
      toast("Select a plant profile and photograph first.", "error");
      return;
    }
    try {
      const d = await withLoading(
        "Saplocare is examining your plant",
        () => PGApi.scan(state.activeId, file),
        "Comparing visible symptoms with your plant profile and latest sensor readings.",
      );
      showResult("#scan-result", "#scan-result-text", d.result);
      await loadHistory();
      toast("Saplocare assessment complete.");
    } catch (_) {}
  });
  getElement("#before-photo")?.addEventListener("change", () => updateComparePreview("#before-photo", "#before-preview"));
  getElement("#after-photo")?.addEventListener("change", () => updateComparePreview("#after-photo", "#after-preview"));
  getElement("#compare-photos")?.addEventListener("click", async () => {
    try {
      const d = await withLoading(
        "Comparing plant recovery",
        () =>
          PGApi.compare(
            state.activeId,
            getElement("#before-photo").files[0],
            getElement("#after-photo").files[0],
          ),
        "Looking for visible changes between the two photographs.",
      );
      showResult("#compare-result", "#compare-result-text", d.result);
      toast("Photo comparison complete.");
    } catch (_) {}
  });
  getElement("#generate-rescue")?.addEventListener("click", async () => {
    if (!state.activeId) {
      toast("Select a plant profile first.", "error");
      return;
    }
    try {
      const d = await withLoading(
        "Preparing your plant rescue plan",
        () => PGApi.rescue(state.activeId),
        "Reviewing sensor readings, care history and previous assessments.",
      );
      showResult("#rescue-result", "#rescue-result-text", d.result);
      toast("Rescue plan generated.");
    } catch (_) {}
  });
  getElement("#refresh-history")?.addEventListener("click", () =>
    loadHistory()
      .then(() => toast("Case history refreshed."))
      .catch((e) => toast(e.message, "error")),
  );
  getElement("#replay-position")?.addEventListener("input", () => renderIncidentReplay());
  getElement("#start-crop-camera")?.addEventListener("click", startCropCamera);
  getElement("#stop-crop-camera")?.addEventListener("click", stopCropCamera);
  getElement("#start-crop-loop")?.addEventListener("click", startCropLoop);
  getElement("#stop-crop-loop")?.addEventListener("click", stopCropLoop);
  getElement("#capture-crop-now")?.addEventListener("click", async () => {
    try {
      if (!state.activeId) { toast("Select a plant profile first.", "error"); return; }
      if (!PGApi.authorized()) { toast("Connect this device to the same backend and operator token first.", "error"); return; }
      if (state.cropCameraStream) {
        await sendCropSnapshot(await captureCropPhoto());
      } else {
        await PGApi.requestCropCapture(state.activeId);
        toast("Capture requested from the connected camera device.");
      }
    } catch (error) {
      toast(error.message, "error");
    }
  });
  getElement("#ack-crop-alert")?.addEventListener("click", (event) =>
    acknowledgeVisibleCropAlert(event.currentTarget),
  );
  getElement("#overview-crop-alert-ack")?.addEventListener("click", (event) =>
    acknowledgeVisibleCropAlert(event.currentTarget),
  );
  updateCropScheduleLabel();
  if (state.page === "monitoring") refreshCropWatch();
  window.addEventListener("beforeunload", () => {
    state.cropCameraStream?.getTracks().forEach((track) => track.stop());
    clearTimeout(state.cropCaptureTimer);
  });
  getElement("#identify-plant")?.addEventListener("click", async () => {
    const file = getElement("#identify-photo").files[0];
    if (!file) return;
    try {
      const d = await withLoading(
        "Identifying your plant",
        () => PGApi.identify(file),
        "Gemini is analysing the plant photograph.",
      );
      showResult("#identify-result", "#identify-result-text", d.result);
      toast("Identification returned. Review its confidence and evidence.");
    } catch (_) {}
  });
  // Assistant conversation
  getElements(".suggestion").forEach((b) =>
    b.addEventListener("click", () => {
      getElement("#assistant-question").value = b.dataset.question;
      getElement("#assistant-question").focus();
    }),
  );
  getElement("#assistant-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const question = getElement("#assistant-question").value.trim();
    if (!question) return;
    getElement("#assistant-question").value = "";
    appendChat("user", question);
    const submit = getElement(".send-button");
    submit.disabled = true;
    try {
      const data = await PGApi.assistant({
        question,
        plant_id: state.activeId ? Number(state.activeId) : null,
        weather: state.weather,
      });
      appendChat(
        "assistant",
        data.answer || "No displayable answer was returned.",
      );
    } catch (error) {
      appendChat(
        "assistant",
        `I couldn't reach the plant-care service: ${error.message}`,
      );
    } finally {
      submit.disabled = false;
    }
  });
  getElement("#assistant-question")?.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      getElement("#assistant-form").requestSubmit();
    }
  });
  getElement("#care-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.activeId) {
      toast("Select a plant profile first.", "error");
      return;
    }
    try {
      await PGApi.addCareEvent({
        plant_id: Number(state.activeId),
        event_type: getElement("#care-type").value,
        notes: getElement("#care-notes").value.trim(),
      });
      getElement("#care-notes").value = "";
      await loadCareTimeline();
      toast("Care event saved.");
    } catch (error) {
      toast(error.message, "error");
    }
  });
  getElement("#download-passport")?.addEventListener("click", async () => {
    if (!state.activeId) {
      toast("Select a plant profile first.", "error");
      return;
    }
    try {
      const data = await PGApi.passport(state.activeId, state.weather);
      const blob = new Blob(
        [JSON.stringify({ passport_version: 1, ...data }, null, 2)],
        { type: "application/json" },
      );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `saploguard-plant-${state.activeId}-passport.json`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      toast(e.message, "error");
    }
  });
  getElements("[data-copy]").forEach((b) =>
    b.addEventListener("click", () => {
      const text = getElement(`#${b.dataset.copy}`).innerText;
      navigator.clipboard
        ?.writeText(text)
        .then(() => toast("Report copied."))
        .catch(() => toast("Clipboard access unavailable.", "error"));
    }),
  );

  ["pump-flow", "water-cost", "camera-watts", "camera-minutes", "power-cost"].forEach((name) => {
    const field = getElement(`#estimate-${name}`);
    if (!field) return;
    const key = `pg_estimate_${name}`;
    const saved = localStorage.getItem(key);
    if (saved !== null) field.value = saved;
    field.addEventListener("input", () => {
      localStorage.setItem(key, field.value);
      renderArchitectureMetrics();
    });
  });

  refreshIcons();
  if (state.page === "plants") fillProfileForm();
  if (PGApi.connected()) {
    refreshAll().then(() => {
      if (state.page === "watering") refreshHardware().catch(() => {});
      if (state.page === "phytocare" && state.activeId) loadHistory().catch(() => {});
      if (state.page === "ai-hub" && state.activeId) {
        loadCareTimeline().catch(() => {});
        loadAiTools().catch(() => {});
      }
      if (state.page === "passport" && state.activeId) renderPassport().catch(() => {});
    });
  } else showCachedDashboard();
  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    navigator.serviceWorker.register("./service-worker.js").catch(() => {});
  }
  const pollingInterval = state.page === "monitoring" ? 5000 : 4000;
  setInterval(updateSaplocareReminder, 60000);
  state.pollTimer = setInterval(() => {
    if (PGApi.connected()) {
      refreshAll();
      refreshHardware().catch(() => {});
    }
  }, pollingInterval);
})();
