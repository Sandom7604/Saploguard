#include <stdlib.h>
#include <string.h>

// ---------------- SENSOR PINS ----------------
const byte MOISTURE_PIN = A0;
const byte LDR_PIN = A1;
const byte FIRE_SENSOR_PIN = 2; // Digital OUT from an IR/flame sensor module
const byte BUZZER_PIN = 3;
// THE SINGLE PUMP-CONNECTION CONFIGURATION VALUE.
// Leave false until the low-voltage relay/pump circuit is physically wired
// and checked. Set true only after an adult has verified the wiring.
const bool PUMP_CONNECTED = true;

// Active-LOW relay module.
const byte RELAY_PIN = 7;
const byte RELAY_ON = LOW;
const byte RELAY_OFF = HIGH;

// ---------------- SAFETY LIMITS ----------------
const unsigned long MAX_PUMP_RUNTIME_MS = 3000UL;
const unsigned long AUTO_PULSE_MS = 3000UL;
const unsigned long AUTO_RETRY_INTERVAL_MS = 3600000UL;
const unsigned long MIN_PUMP_COOLDOWN_MS = 0UL;
const unsigned int MOISTURE_HYSTERESIS = 20;
// This catches the user's observed near-air reading (~1000), but is only a
// plausibility guard. An analogue sensor cannot prove that its probe is present.
const int MOISTURE_OPEN_PROBE_GUARD = 990;

// ---------------- OPERATING MODE ----------------
enum OperatingMode { DATA_COLLECTION, PLANT_CARE };
OperatingMode currentMode = DATA_COLLECTION;

// ---------------- PUMP / AUTO STATE ----------------
bool pumpRunning = false;
bool autoWateringEnabled = false;
bool autoArmed = true;
bool awaitingWaterResponse = false;
unsigned long lastAutoWaterTime = 0;
byte autoRetryCount = 0;
int autoDryThreshold = -1;
unsigned long pumpStartTime = 0;
unsigned long currentPumpDurationMs = 0;
unsigned long lastPumpStopTime = 0;
bool hasWatered = false;

// Fire response state. A continuous LOW signal must last 5 seconds.
const unsigned long FIRE_CONFIRMATION_MS = 5000UL;
const unsigned long FIRE_PUMP_RESTART_DELAY_MS = 1000UL;
unsigned long fireDetectedSince = 0;
unsigned long lastFirePumpStopTime = 0;
bool fireConfirmed = false;
bool fireBuzzerSilenced = false;
bool visualMajorBuzzerEnabled = false;
unsigned long visualBuzzerStartedAt = 0;
bool pumpFaultBuzzerEnabled = false;
unsigned long pumpFaultBuzzerStartedAt = 0;
const unsigned long FIRE_BUZZER_MAX_MS = 120000UL;
const unsigned long VISUAL_BUZZER_MAX_MS = 60000UL;
const unsigned long PUMP_FAULT_BUZZER_MAX_MS = 60000UL;
const unsigned long BUZZER_CYCLE_MS = 1000UL;
const unsigned long BUZZER_ON_MS = 250UL;

// ---------------- SERIAL COMMAND BUFFER ----------------
char commandBuffer[40];
byte commandIndex = 0;

void printPumpStatus(const char *status, unsigned long durationMs = 0) {
  Serial.print("{\"type\":\"pump\",\"status\":\"");
  Serial.print(status);
  Serial.print("\",\"duration_ms\":");
  Serial.print(durationMs);
  Serial.println("}");
}

void printModeStatus(const char *mode) {
  Serial.print("{\"type\":\"mode\",\"mode\":\"");
  Serial.print(mode);
  Serial.println("\"}");
}

void printAutoStatus(const char *status) {
  Serial.print("{\"type\":\"auto\",\"status\":\"");
  Serial.print(status);
  Serial.print("\",\"enabled\":");
  Serial.print(autoWateringEnabled ? "true" : "false");
  Serial.print(",\"threshold\":");
  Serial.print(autoDryThreshold);
  Serial.println("}");
}

void printConfiguration() {
  Serial.print("{\"type\":\"config\",\"pump_connected\":");
  Serial.print(PUMP_CONNECTED ? "true" : "false");
  Serial.println("}");
}

void stopPump(const char *reason = "OFF") {
  if (PUMP_CONNECTED) digitalWrite(RELAY_PIN, RELAY_OFF);
  if (pumpRunning) {
    unsigned long runTime = (unsigned long)(millis() - pumpStartTime);
    pumpRunning = false;
    lastPumpStopTime = millis();
    hasWatered = true;
    printPumpStatus(reason, runTime);
  } else if (strcmp(reason, "STOP_COMMAND_RECEIVED") == 0) {
    printPumpStatus(reason);
  }
}

bool canStartPump() {
  if (!PUMP_CONNECTED) { printPumpStatus("NOT_CONNECTED"); return false; }
  if (currentMode != PLANT_CARE) { printPumpStatus("DISABLED_IN_COLLECTION_MODE"); return false; }
  if (pumpRunning) { printPumpStatus("BUSY"); return false; }
  if (hasWatered && (unsigned long)(millis() - lastPumpStopTime) < MIN_PUMP_COOLDOWN_MS) {
    printPumpStatus("COOLDOWN"); return false;
  }
  return true;
}

void startPump(unsigned long durationMs, bool automatic) {
  if (!canStartPump()) return;
  if (durationMs == 0 || durationMs > MAX_PUMP_RUNTIME_MS) {
    printPumpStatus("INVALID_DURATION"); return;
  }
  digitalWrite(RELAY_PIN, RELAY_ON);
  pumpStartTime = millis();
  currentPumpDurationMs = durationMs;
  pumpRunning = true;
  printPumpStatus(automatic ? "AUTO_ON" : "ON", durationMs);
}

void startFirePumpPulse() {
  // Fire response is allowed in collection mode. Normal plant-care
  // watering remains restricted to PLANT_CARE mode.
  if (!PUMP_CONNECTED || pumpRunning) return;
  digitalWrite(RELAY_PIN, RELAY_ON);
  pumpStartTime = millis();
  currentPumpDurationMs = MAX_PUMP_RUNTIME_MS;
  pumpRunning = true;
  printPumpStatus("FIRE_AUTO_ON", MAX_PUMP_RUNTIME_MS);
}

void setMode(const char *requestedMode) {
  if (strcmp(requestedMode, "COLLECTION") == 0) {
    autoWateringEnabled = false;
    autoDryThreshold = -1;
    awaitingWaterResponse = false;
    autoRetryCount = 0;
    stopPump();
    currentMode = DATA_COLLECTION;
    printAutoStatus("DISABLED");
    printModeStatus("DATA_COLLECTION");
  } else if (strcmp(requestedMode, "CARE") == 0) {
    currentMode = PLANT_CARE;
    printModeStatus("PLANT_CARE");
  } else {
    printModeStatus("INVALID");
  }
}

void processCommand(char *command) {
  if (strcmp(command, "BUZZER:MAJOR") == 0) {
    visualMajorBuzzerEnabled = true;
    visualBuzzerStartedAt = millis();
    Serial.println("{\"type\":\"buzzer\",\"status\":\"MAJOR_ALERT\"}");
    return;
  }
  if (strcmp(command, "BUZZER:SILENCE") == 0) {
    visualMajorBuzzerEnabled = false;
    pumpFaultBuzzerEnabled = false;
    fireBuzzerSilenced = true;
    Serial.println("{\"type\":\"buzzer\",\"status\":\"ACKNOWLEDGED\"}");
    return;
  }
  if (strcmp(command, "STOP") == 0) {
    autoWateringEnabled = false;
    autoDryThreshold = -1;
    awaitingWaterResponse = false;
    stopPump("STOP_COMMAND_RECEIVED");
    printAutoStatus("DISABLED");
    return;
  }
  if (strncmp(command, "MODE:", 5) == 0) { setMode(command + 5); return; }
  if (strncmp(command, "PUMP:", 5) == 0) {
    const char *durationText = command + 5;
    if (*durationText == '\0') { printPumpStatus("INVALID_COMMAND"); return; }
    for (const char *p = durationText; *p != '\0'; p++) {
      if (*p < '0' || *p > '9') { printPumpStatus("INVALID_COMMAND"); return; }
    }
    startPump(strtoul(durationText, NULL, 10), false);
    return;
  }
  if (strcmp(command, "AUTO:OFF") == 0) {
    autoWateringEnabled = false;
    autoDryThreshold = -1;
    awaitingWaterResponse = false;
    autoRetryCount = 0;
    printAutoStatus("DISABLED");
    return;
  }
  if (strncmp(command, "AUTO:ON:", 8) == 0) {
    const char *thresholdText = command + 8;
    if (currentMode != PLANT_CARE || !PUMP_CONNECTED) {
      printAutoStatus("REJECTED_HARDWARE_OR_MODE"); return;
    }
    if (*thresholdText == '\0') { printAutoStatus("INVALID_THRESHOLD"); return; }
    for (const char *p = thresholdText; *p != '\0'; p++) {
      if (*p < '0' || *p > '9') { printAutoStatus("INVALID_THRESHOLD"); return; }
    }
    int threshold = atoi(thresholdText);
    if (threshold < 1 || threshold >= MOISTURE_OPEN_PROBE_GUARD) {
      printAutoStatus("INVALID_THRESHOLD"); return;
    }
    autoDryThreshold = threshold;
    autoWateringEnabled = true;
    pumpFaultBuzzerEnabled = false;
    autoArmed = true;
    awaitingWaterResponse = false;
    autoRetryCount = 0;
    printAutoStatus("ENABLED");
    return;
  }
  Serial.println("{\"type\":\"command\",\"status\":\"UNKNOWN\"}");
}

void readCommands() {
  while (Serial.available() > 0) {
    char incoming = (char)Serial.read();
    if (incoming == '\n' || incoming == '\r') {
      if (commandIndex > 0) {
        commandBuffer[commandIndex] = '\0';
        processCommand(commandBuffer);
        commandIndex = 0;
      }
    } else if (commandIndex < sizeof(commandBuffer) - 1) {
      commandBuffer[commandIndex++] = incoming;
    } else {
      commandIndex = 0;
      Serial.println("{\"type\":\"command\",\"status\":\"TOO_LONG\"}");
    }
  }
}

void setup() {
  // Keep an active-LOW relay de-energised at boot.
  digitalWrite(RELAY_PIN, RELAY_OFF);
  pinMode(RELAY_PIN, OUTPUT);
  Serial.begin(9600);
  pinMode(FIRE_SENSOR_PIN, INPUT_PULLUP);
  pinMode(BUZZER_PIN, OUTPUT);
  printConfiguration();
  printModeStatus("DATA_COLLECTION");
  printPumpStatus(PUMP_CONNECTED ? "READY" : "NOT_CONNECTED");
}

void loop() {
  readCommands();

  // Read the fire input continuously, independently of the slower
  // dashboard sensor-reporting interval.
  int liveFireSignal = digitalRead(FIRE_SENSOR_PIN); // LOW = triggered

  if (liveFireSignal == 0) {
    if (fireDetectedSince == 0) {
      fireDetectedSince = millis();
    }

    if (!fireConfirmed &&
        (unsigned long)(millis() - fireDetectedSince) >= FIRE_CONFIRMATION_MS) {
      fireConfirmed = true;
      Serial.println("{\"type\":\"fire\",\"status\":\"CONFIRMED\"}");
    }

    // Run bounded 3-second pulses, with a short pause between pulses.
    // The sensor is rechecked continuously; clearing the signal stops the pump.
    if (fireConfirmed && !pumpRunning && PUMP_CONNECTED &&
        (unsigned long)(millis() - lastFirePumpStopTime) >= FIRE_PUMP_RESTART_DELAY_MS) {
      startFirePumpPulse();
    }
  } else {
    fireDetectedSince = 0;
    fireBuzzerSilenced = false;
    if (fireConfirmed) {
      fireConfirmed = false;
      if (pumpRunning) {
        stopPump("FIRE_CLEARED");
      }
      lastFirePumpStopTime = millis();
      Serial.println("{\"type\":\"fire\",\"status\":\"CLEARED\"}");
    }
  }

  bool fireBuzzerActive = liveFireSignal == 0 && !fireBuzzerSilenced && fireDetectedSince != 0;
  if (fireBuzzerActive && (unsigned long)(millis() - fireDetectedSince) >= FIRE_BUZZER_MAX_MS) {
    fireBuzzerSilenced = true;
    fireBuzzerActive = false;
    Serial.println("{\"type\":\"buzzer\",\"status\":\"FIRE_TIMEOUT\"}");
  }

  bool cropBuzzerActive = visualMajorBuzzerEnabled;
  if (cropBuzzerActive && (unsigned long)(millis() - visualBuzzerStartedAt) >= VISUAL_BUZZER_MAX_MS) {
    visualMajorBuzzerEnabled = false;
    cropBuzzerActive = false;
    Serial.println("{\"type\":\"buzzer\",\"status\":\"MAJOR_TIMEOUT\"}");
  }
  bool pumpFaultBuzzerActive = pumpFaultBuzzerEnabled;
  if (pumpFaultBuzzerActive && (unsigned long)(millis() - pumpFaultBuzzerStartedAt) >= PUMP_FAULT_BUZZER_MAX_MS) {
    pumpFaultBuzzerEnabled = false;
    pumpFaultBuzzerActive = false;
    Serial.println("{\"type\":\"buzzer\",\"status\":\"PUMP_FAULT_TIMEOUT\"}");
  }

  bool beepWindow = (millis() % BUZZER_CYCLE_MS) < BUZZER_ON_MS;
  digitalWrite(BUZZER_PIN, (fireBuzzerActive || cropBuzzerActive || pumpFaultBuzzerActive) && beepWindow ? HIGH : LOW);

  // Hardware-side timeout
  if (pumpRunning) {
    unsigned long elapsed = (unsigned long)(millis() - pumpStartTime);
    if (elapsed >= currentPumpDurationMs) {
      stopPump("PULSE_COMPLETE");
      if (fireConfirmed) lastFirePumpStopTime = millis();
    } else if (elapsed >= MAX_PUMP_RUNTIME_MS) {
      stopPump("MAX_RUNTIME_REACHED");
      if (fireConfirmed) lastFirePumpStopTime = millis();
    }
  }

  static unsigned long lastSensorRead = 0;
  const unsigned long SENSOR_INTERVAL_MS = 2000UL;
  if ((unsigned long)(millis() - lastSensorRead) >= SENSOR_INTERVAL_MS) {
    lastSensorRead = millis();
    int lightValue = analogRead(LDR_PIN);
    int moistureValue = analogRead(MOISTURE_PIN);
    int fireSignal = digitalRead(FIRE_SENSOR_PIN); // LOW = sensor signal detected
    
    if (autoWateringEnabled && currentMode == PLANT_CARE && PUMP_CONNECTED) {
      if (moistureValue >= MOISTURE_OPEN_PROBE_GUARD) {
        autoArmed = false;
        printAutoStatus("SENSOR_READING_IMPLAUSIBLE");
      // Higher raw ADC means drier soil on this probe. A lower reading past
      // the hysteresis margin confirms that the previous pulse reached soil.
      } else if (awaitingWaterResponse && moistureValue < autoDryThreshold - (int)MOISTURE_HYSTERESIS) {
        awaitingWaterResponse = false;
        autoRetryCount = 0;
        autoArmed = true;
        printAutoStatus("MOISTURE_RESPONDED");
      } else if (awaitingWaterResponse &&
                 moistureValue >= autoDryThreshold - (int)MOISTURE_HYSTERESIS &&
                 (unsigned long)(millis() - lastAutoWaterTime) >= AUTO_RETRY_INTERVAL_MS) {
        if (autoRetryCount < 3 && !pumpRunning) {
          startPump(AUTO_PULSE_MS, true);
          if (pumpRunning) {
            autoRetryCount++;
            lastAutoWaterTime = millis();
            printAutoStatus("RETRYING");
          }
        } else if (autoRetryCount >= 3) {
          autoWateringEnabled = false;
          autoDryThreshold = -1;
          awaitingWaterResponse = false;
          pumpFaultBuzzerEnabled = true;
          pumpFaultBuzzerStartedAt = millis();
          Serial.println("{\"type\":\"buzzer\",\"status\":\"PUMP_FAULT_ALERT\"}");
          printAutoStatus("PUMP_MAY_NOT_BE_WORKING");
        }
      } else if (moistureValue < autoDryThreshold - (int)MOISTURE_HYSTERESIS) {
        autoArmed = true;
      } else if (moistureValue >= autoDryThreshold && autoArmed && !pumpRunning) {
        startPump(AUTO_PULSE_MS, true);
        if (pumpRunning) {
          autoArmed = false;
          awaitingWaterResponse = true;
          lastAutoWaterTime = millis();
          autoRetryCount = 0;
        }
      }
    }

    Serial.print("{\"type\":\"sensor\",\"light\":"); Serial.print(lightValue);
    Serial.print(",\"moisture\":"); Serial.print(moistureValue);
    Serial.print(",\"ir\":"); Serial.print(fireSignal);
    Serial.println("}");
  }
}
