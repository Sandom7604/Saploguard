// PHYTOGUARD - temporary moisture-only data collection
// Reads the resistive soil-moisture sensor on A0.
// Light and IR are deliberately null until those sensors are connected.
// This sketch never activates a pump or relay.

const byte MOISTURE_PIN = A0;
const unsigned long SAMPLE_INTERVAL_MS = 2000UL;
unsigned long lastSampleAt = 0;

void setup() {
  Serial.begin(9600);
}

void loop() {
  const unsigned long now = millis();
  if (now - lastSampleAt >= SAMPLE_INTERVAL_MS) {
    lastSampleAt = now;
    const int moisture = analogRead(MOISTURE_PIN);

    Serial.print("{\"moisture\":");
    Serial.print(moisture);
    Serial.println(",\"light\":null,\"ir\":null}");
  }
}
