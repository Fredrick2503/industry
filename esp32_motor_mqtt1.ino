
#include <Arduino.h>
#include <math.h>
#include <WiFi.h>
#include <PubSubClient.h>

// =====================================
// WIFI + MQTT CONFIGURATION
// =====================================
// Replace these values before uploading.
const char* WIFI_SSID = "YOUR_2.4GHz_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";

// Use the computer's LAN IPv4 address where Mosquitto is running.
// Do NOT use localhost or 127.0.0.1 here.
const char* MQTT_BROKER = "10.67.253.201";
const uint16_t MQTT_PORT = 1883;
const char* MQTT_CLIENT_ID = "esp32_motor_monitor";

const char* TOPIC_TELEMETRY = "motor/telemetry";
const char* TOPIC_COMMAND = "motor/command";
const char* TOPIC_STATUS = "motor/status";

WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);
unsigned long lastMqttReconnectAttempt = 0;

// =====================================
// PIN CONFIGURATION
// =====================================

// L298N
#define ENA 25
#define IN1 26
#define IN2 27

// GY-61 / ADXL335
#define X_PIN 34
#define Y_PIN 35
#define Z_PIN 32

// IR RPM sensor
#define IR_PIN 33

// =====================================
// CONFIGURATION
// =====================================

const int SAMPLE_COUNT = 256;

const int pulsesPerRevolution = 1;

// Maximum allowed PWM command
int maxPWM = 255;

// Sensor sampling interval
const unsigned long sensorInterval = 500;

// =====================================
// MOTOR VARIABLES
// =====================================

int motorSpeed = 0;
bool reverseDirection = false;

// =====================================
// RPM VARIABLES
// =====================================

volatile unsigned long pulseCount = 0;

float rpm = 0;

unsigned long lastRPMTime = 0;

// =====================================
// VIBRATION VARIABLES
// =====================================

float xRMS = 0;
float yRMS = 0;
float zRMS = 0;

float totalRMS = 0;

float xMean = 0;
float yMean = 0;
float zMean = 0;

int xPeakToPeak = 0;
int yPeakToPeak = 0;
int zPeakToPeak = 0;

// =====================================
// STRESS TEST STATE
// =====================================

enum TestMode {
  IDLE,
  SWEEP_MODE,
  RAMP_MODE
};

TestMode testMode = IDLE;

int sweepStart = 80;
int sweepEnd = 255;
int sweepStep = 15;
int sweepHoldSeconds = 5;

int currentSweepSpeed = 80;

unsigned long sweepTimer = 0;

int rampStart = 80;
int rampEnd = 220;

unsigned long rampDuration = 10000;
unsigned long rampStartTime = 0;

// =====================================
// TIMING
// =====================================

unsigned long lastSensorTime = 0;

// =====================================
// FUNCTION DECLARATIONS
// =====================================

void startMotor(int speed);
void stopMotor();
void setDirection(bool reverse);

void IRAM_ATTR countPulse();

void calculateRPM();
void readVibration();
void printData();

void startSweep(int startSpeed, int endSpeed,
                int step, int holdSeconds);

void startRamp(int startSpeed, int endSpeed,
               int durationSeconds);

void updateStressTest();
void abortTest();

void processCommand(String command);
void printStatus();
void printHelp();
void connectWiFi();
void reconnectMQTT();
void mqttCallback(char* topic, byte* payload, unsigned int length);
void publishStatus();

// =====================================
// WIFI + MQTT FUNCTIONS
// =====================================

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;

  Serial.println();
  Serial.println("========================================");
  Serial.println("          WIFI CONNECTION CHECK");
  Serial.println("========================================");
  Serial.print("SSID: ");
  Serial.println(WIFI_SSID);

  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  Serial.print("Connecting to Wi-Fi");
  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startAttempt < 20000) {
    delay(500);
    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println();
    Serial.println("[SUCCESS] WIFI CONNECTED");
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
    Serial.print("Gateway: ");
    Serial.println(WiFi.gatewayIP());
    Serial.print("Subnet: ");
    Serial.println(WiFi.subnetMask());
    Serial.print("Signal strength: ");
    Serial.print(WiFi.RSSI());
    Serial.println(" dBm");
  } else {
    Serial.println();
    Serial.println("[ERROR] WIFI CONNECTION FAILED");
    Serial.print("WiFi.status() code: ");
    Serial.println(WiFi.status());
    Serial.println("Check SSID/password and use a 2.4 GHz network.");
    Serial.println("Will retry automatically.");
  }
  Serial.println("========================================");
}

const char* mqttErrorDescription(int state) {
  switch (state) {
    case -4: return "Connection timeout";
    case -3: return "Connection lost";
    case -2: return "Network/broker connection failed";
    case -1: return "Disconnected";
    case  1: return "Incorrect MQTT protocol";
    case  2: return "Client ID rejected";
    case  3: return "Broker unavailable";
    case  4: return "Bad username or password";
    case  5: return "Not authorized";
    default: return "Unknown MQTT error";
  }
}

void publishStatus() {
  if (!mqttClient.connected()) return;

  const char* modeName = "MANUAL";
  if (testMode == SWEEP_MODE) modeName = "SWEEP";
  if (testMode == RAMP_MODE) modeName = "RAMP";

  char payload[192];
  snprintf(payload, sizeof(payload),
    "{\"motor_running\":%s,\"pwm\":%d,\"mode\":\"%s\",\"direction\":\"%s\"}",
    motorSpeed > 0 ? "true" : "false", motorSpeed, modeName,
    reverseDirection ? "REV" : "FWD");
  mqttClient.publish(TOPIC_STATUS, payload, true);
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  if (String(topic) != TOPIC_COMMAND) return;

  String command;
  command.reserve(length + 1);
  for (unsigned int i = 0; i < length; i++) command += (char)payload[i];
  command.trim();

  Serial.print("MQTT command received: ");
  Serial.println(command);
  processCommand(command);
  publishStatus();
}

void reconnectMQTT() {
  if (WiFi.status() != WL_CONNECTED || mqttClient.connected()) return;

  Serial.println();
  Serial.println("========================================");
  Serial.println("          MQTT BROKER CHECK");
  Serial.println("========================================");
  Serial.print("Broker IP: ");
  Serial.println(MQTT_BROKER);
  Serial.print("Broker port: ");
  Serial.println(MQTT_PORT);
  Serial.print("Client ID: ");
  Serial.println(MQTT_CLIENT_ID);
  Serial.println("Connecting to Mosquitto...");

  if (mqttClient.connect(MQTT_CLIENT_ID)) {
    Serial.println("[SUCCESS] MQTT BROKER CONNECTED");

    Serial.print("Subscribing to: ");
    Serial.println(TOPIC_COMMAND);
    if (mqttClient.subscribe(TOPIC_COMMAND)) {
      Serial.println("[SUCCESS] COMMAND TOPIC SUBSCRIBED");
    } else {
      Serial.println("[ERROR] COMMAND TOPIC SUBSCRIPTION FAILED");
    }

    publishStatus();
    Serial.print("Status topic: ");
    Serial.println(TOPIC_STATUS);
    Serial.println("Waiting for MQTT commands and publishing telemetry.");
  } else {
    int state = mqttClient.state();
    Serial.println("[ERROR] MQTT CONNECTION FAILED");
    Serial.print("MQTT state code: ");
    Serial.println(state);
    Serial.print("Reason: ");
    Serial.println(mqttErrorDescription(state));
    Serial.println("Check Mosquitto, broker IP, port and Windows Firewall.");
  }
  Serial.println("========================================");
}

// =====================================
// SETUP
// =====================================

void setup() {

  Serial.begin(115200);
  delay(500);
  Serial.println();
  Serial.println("========================================");
  Serial.println(" ESP32 MOTOR MONITOR + MQTT STARTING");
  Serial.println(" Serial Monitor baud rate: 115200");
  Serial.println("========================================");

  pinMode(ENA, OUTPUT);
  pinMode(IN1, OUTPUT);
  pinMode(IN2, OUTPUT);

  pinMode(IR_PIN, INPUT_PULLUP);

  // ESP32 ADC
  analogReadResolution(12);

  analogSetPinAttenuation(X_PIN, ADC_11db);
  analogSetPinAttenuation(Y_PIN, ADC_11db);
  analogSetPinAttenuation(Z_PIN, ADC_11db);

  // ESP32 Arduino Core 3.x PWM
  analogWriteResolution(ENA, 8);

  // RPM interrupt
  attachInterrupt(
    digitalPinToInterrupt(IR_PIN),
    countPulse,
    FALLING
  );

  stopMotor();

  lastRPMTime = millis();

  // Connect ESP32 to Wi-Fi and MQTT broker.
  connectWiFi();
  mqttClient.setServer(MQTT_BROKER, MQTT_PORT);
  mqttClient.setCallback(mqttCallback);
  mqttClient.setBufferSize(512);
  mqttClient.setKeepAlive(30);
  reconnectMQTT();

  Serial.println();
  Serial.println("====================================");
  Serial.println(" ESP32 MOTOR STRESS TEST SYSTEM");
  Serial.println("====================================");

  Serial.println("12V DC MOTOR");
  Serial.println("L298N MOTOR DRIVER");
  Serial.println("GY-61 VIBRATION MONITOR");

  Serial.println();
  Serial.println("Type HELP for commands.");

  Serial.println();
  Serial.println("MQTT telemetry topic: motor/telemetry");
  Serial.println("MQTT command topic: motor/command");
  Serial.println("MQTT status topic: motor/status");
}

// =====================================
// MOTOR CONTROL
// =====================================

void setDirection(bool reverse) {

  reverseDirection = reverse;

  if (reverse) {
    digitalWrite(IN1, LOW);
    digitalWrite(IN2, HIGH);
  }
  else {
    digitalWrite(IN1, HIGH);
    digitalWrite(IN2, LOW);
  }
}

void startMotor(int speed) {

  speed = constrain(speed, 0, maxPWM);

  motorSpeed = speed;

  if (speed == 0) {
    stopMotor();
    return;
  }

  setDirection(reverseDirection);

  analogWrite(ENA, motorSpeed);
}

void stopMotor() {

  analogWrite(ENA, 0);

  digitalWrite(IN1, LOW);
  digitalWrite(IN2, LOW);

  motorSpeed = 0;
}

// =====================================
// RPM SENSOR
// =====================================

void IRAM_ATTR countPulse() {
  pulseCount++;
}

void calculateRPM() {

  unsigned long now = millis();

  if (now - lastRPMTime >= 1000) {

    noInterrupts();

    unsigned long pulses = pulseCount;
    pulseCount = 0;

    interrupts();

    rpm = (pulses * 60.0) / pulsesPerRevolution;

    lastRPMTime = now;
  }
}

// =====================================
// VIBRATION MEASUREMENT
// =====================================

void readVibration() {

  float xMeanCalc = 0;
  float yMeanCalc = 0;
  float zMeanCalc = 0;

  float xM2 = 0;
  float yM2 = 0;
  float zM2 = 0;

  int xMin = 4095;
  int yMin = 4095;
  int zMin = 4095;

  int xMax = 0;
  int yMax = 0;
  int zMax = 0;

  // Welford's online variance calculation
  for (int i = 1; i <= SAMPLE_COUNT; i++) {

    int x = analogRead(X_PIN);
    int y = analogRead(Y_PIN);
    int z = analogRead(Z_PIN);

    // Track raw sensor minimum and maximum
    if (x < xMin) xMin = x;
    if (x > xMax) xMax = x;

    if (y < yMin) yMin = y;
    if (y > yMax) yMax = y;

    if (z < zMin) zMin = z;
    if (z > zMax) zMax = z;

    // X axis
    float dx = x - xMeanCalc;
    xMeanCalc += dx / i;
    xM2 += dx * (x - xMeanCalc);

    // Y axis
    float dy = y - yMeanCalc;
    yMeanCalc += dy / i;
    yM2 += dy * (y - yMeanCalc);

    // Z axis
    float dz = z - zMeanCalc;
    zMeanCalc += dz / i;
    zM2 += dz * (z - zMeanCalc);

    delayMicroseconds(1000);
  }

  // Mean ADC values
  xMean = xMeanCalc;
  yMean = yMeanCalc;
  zMean = zMeanCalc;

  // AC vibration RMS
  xRMS = sqrt(xM2 / SAMPLE_COUNT);
  yRMS = sqrt(yM2 / SAMPLE_COUNT);
  zRMS = sqrt(zM2 / SAMPLE_COUNT);

  totalRMS = sqrt(
    xRMS * xRMS +
    yRMS * yRMS +
    zRMS * zRMS
  );

  // Peak-to-peak values
  xPeakToPeak = xMax - xMin;
  yPeakToPeak = yMax - yMin;
  zPeakToPeak = zMax - zMin;
}

// =====================================
// CSV OUTPUT
// =====================================

void printData() {

  const char* modeName = "MANUAL";
  if (testMode == SWEEP_MODE) modeName = "SWEEP";
  if (testMode == RAMP_MODE) modeName = "RAMP";

  // Publish structured JSON for the Python dashboard.
  if (mqttClient.connected()) {
    char payload[512];
    snprintf(payload, sizeof(payload),
      "{\"time_ms\":%lu,\"mode\":\"%s\",\"pwm\":%d,\"direction\":\"%s\","
      "\"x_mean\":%.1f,\"y_mean\":%.1f,\"z_mean\":%.1f,"
      "\"x_rms\":%.2f,\"y_rms\":%.2f,\"z_rms\":%.2f,\"total_rms\":%.2f,"
      "\"x_p2p\":%d,\"y_p2p\":%d,\"z_p2p\":%d,\"rpm\":%.2f}",
      millis(), modeName, motorSpeed, reverseDirection ? "REV" : "FWD",
      xMean, yMean, zMean, xRMS, yRMS, zRMS, totalRMS,
      xPeakToPeak, yPeakToPeak, zPeakToPeak, rpm
    );
    bool published = mqttClient.publish(TOPIC_TELEMETRY, payload);
    static unsigned long lastPublishDebug = 0;
    if (millis() - lastPublishDebug >= 2000) {
      lastPublishDebug = millis();
      if (published) {
        Serial.println("[MQTT] Telemetry published successfully.");
      } else {
        Serial.println("[ERROR] Telemetry publish failed.");
      }
    }
  } else {
    static unsigned long lastDisconnectedDebug = 0;
    if (millis() - lastDisconnectedDebug >= 5000) {
      lastDisconnectedDebug = millis();
      Serial.println("[WARN] Telemetry not sent: MQTT is disconnected.");
    }
  }

  // Keep a compact JSON diagnostic on Serial for troubleshooting.
  Serial.print("MQTT telemetry | PWM: ");
  Serial.print(motorSpeed);
  Serial.print(" | RPM: ");
  Serial.print(rpm, 1);
  Serial.print(" | Total RMS: ");
  Serial.println(totalRMS, 2);
}

// =====================================
// PWM SWEEP
// =====================================

void startSweep(
  int startSpeed,
  int endSpeed,
  int step,
  int holdSeconds
) {

  if (step <= 0 || holdSeconds <= 0) {
    Serial.println("Invalid sweep parameters.");
    return;
  }

  if (startSpeed < 0 || endSpeed > maxPWM ||
      startSpeed > endSpeed) {
    Serial.println("Invalid PWM range.");
    return;
  }

  stopMotor();

  sweepStart = startSpeed;
  sweepEnd = endSpeed;
  sweepStep = step;
  sweepHoldSeconds = holdSeconds;

  currentSweepSpeed = sweepStart;

  testMode = SWEEP_MODE;

  startMotor(currentSweepSpeed);

  sweepTimer = millis();

  Serial.println();
  Serial.println("PWM SWEEP STARTED");

  Serial.print("Start PWM: ");
  Serial.println(sweepStart);

  Serial.print("End PWM: ");
  Serial.println(sweepEnd);

  Serial.print("Step: ");
  Serial.println(sweepStep);

  Serial.print("Hold seconds: ");
  Serial.println(sweepHoldSeconds);
}

// =====================================
// ACCELERATION RAMP
// =====================================

void startRamp(
  int startSpeed,
  int endSpeed,
  int durationSeconds
) {

  if (durationSeconds <= 0 ||
      startSpeed < 0 ||
      endSpeed > maxPWM) {

    Serial.println("Invalid ramp parameters.");
    return;
  }

  stopMotor();

  rampStart = startSpeed;
  rampEnd = endSpeed;

  rampDuration = (unsigned long)durationSeconds * 1000UL;

  rampStartTime = millis();

  testMode = RAMP_MODE;

  startMotor(rampStart);

  Serial.println();
  Serial.println("ACCELERATION RAMP STARTED");
}

// =====================================
// UPDATE AUTOMATIC TEST
// =====================================

void updateStressTest() {

  unsigned long now = millis();

  // PWM SWEEP
  if (testMode == SWEEP_MODE) {

    if (now - sweepTimer >=
        (unsigned long)sweepHoldSeconds * 1000UL) {

      currentSweepSpeed += sweepStep;

      if (currentSweepSpeed > sweepEnd) {

        stopMotor();

        testMode = IDLE;

        Serial.println();
        Serial.println("SWEEP COMPLETED.");

        return;
      }

      startMotor(currentSweepSpeed);

      sweepTimer = now;

      Serial.print("NEW PWM: ");
      Serial.println(currentSweepSpeed);
    }
  }

  // ACCELERATION RAMP
  else if (testMode == RAMP_MODE) {

    unsigned long elapsed = now - rampStartTime;

    if (elapsed >= rampDuration) {

      startMotor(rampEnd);

      testMode = IDLE;

      Serial.println();
      Serial.println("RAMP COMPLETED.");

      return;
    }

    float progress =
      (float)elapsed / (float)rampDuration;

    int newSpeed = rampStart +
      (int)((rampEnd - rampStart) * progress);

    if (newSpeed != motorSpeed) {
      startMotor(newSpeed);
    }
  }
}

// =====================================
// ABORT TEST
// =====================================

void abortTest() {

  stopMotor();

  testMode = IDLE;

  Serial.println("TEST ABORTED. MOTOR STOPPED.");
}

// =====================================
// STATUS
// =====================================

void printStatus() {

  Serial.println();
  Serial.println("========== MOTOR STATUS ==========");

  Serial.print("PWM: ");
  Serial.println(motorSpeed);

  Serial.print("RPM: ");
  Serial.println(rpm);

  Serial.print("X MEAN: ");
  Serial.println(xMean);

  Serial.print("Y MEAN: ");
  Serial.println(yMean);

  Serial.print("Z MEAN: ");
  Serial.println(zMean);

  Serial.print("X RMS: ");
  Serial.println(xRMS);

  Serial.print("Y RMS: ");
  Serial.println(yRMS);

  Serial.print("Z RMS: ");
  Serial.println(zRMS);

  Serial.print("TOTAL RMS: ");
  Serial.println(totalRMS);

  Serial.print("X P2P: ");
  Serial.println(xPeakToPeak);

  Serial.print("Y P2P: ");
  Serial.println(yPeakToPeak);

  Serial.print("Z P2P: ");
  Serial.println(zPeakToPeak);

  Serial.println("==================================");
}

// =====================================
// HELP
// =====================================

void printHelp() {

  Serial.println();
  Serial.println("========== COMMANDS ==========");

  Serial.println("START");
  Serial.println("STOP");
  Serial.println("SPEED 150");

  Serial.println("SWEEP 80 255 15 5");
  Serial.println("RAMP 80 220 10");

  Serial.println("MAXPWM 230");

  Serial.println("DIR FWD");
  Serial.println("DIR REV");

  Serial.println("COAST");
  Serial.println("ABORT");

  Serial.println("STATUS");
  Serial.println("HELP");

  Serial.println("==============================");

  Serial.println();
  Serial.println("SWEEP format:");
  Serial.println("SWEEP start end step hold_seconds");

  Serial.println();
  Serial.println("RAMP format:");
  Serial.println("RAMP start end duration_seconds");
}

// =====================================
// SERIAL COMMAND PROCESSING
// =====================================

void processCommand(String command) {

  command.trim();
  command.toUpperCase();

  if (command == "HELP") {

    printHelp();
  }

  else if (command == "START") {

    testMode = IDLE;

    startMotor(150);

    Serial.println("MOTOR STARTED.");
  }

  else if (command == "STOP") {

    abortTest();
  }

  else if (command == "COAST") {

    abortTest();
  }

  else if (command == "ABORT") {

    abortTest();
  }

  else if (command == "STATUS") {

    printStatus();
  }

  else if (command.startsWith("SPEED ")) {

    int speed = command.substring(6).toInt();

    if (speed < 0 || speed > maxPWM) {
      Serial.println("PWM outside permitted range.");
    }
    else {
      testMode = IDLE;

      startMotor(speed);

      Serial.print("PWM SET: ");
      Serial.println(speed);
    }
  }

  else if (command.startsWith("MAXPWM ")) {

    int value = command.substring(7).toInt();

    if (value < 1 || value > 255) {
      Serial.println("MAXPWM must be 1 to 255.");
    }
    else {
      maxPWM = value;

      if (motorSpeed > maxPWM) {
        stopMotor();
      }

      Serial.print("MAX PWM SET: ");
      Serial.println(maxPWM);
    }
  }

  else if (command.startsWith("DIR ")) {

    if (command == "DIR FWD") {

      testMode = IDLE;
      stopMotor();

      setDirection(false);

      Serial.println("DIRECTION: FORWARD");
    }

    else if (command == "DIR REV") {

      testMode = IDLE;
      stopMotor();

      setDirection(true);

      Serial.println("DIRECTION: REVERSE");
    }

    else {
      Serial.println("Use DIR FWD or DIR REV.");
    }
  }

  else if (command.startsWith("SWEEP ")) {

    int startSpeed;
    int endSpeed;
    int step;
    int holdSeconds;

    int parsed = sscanf(
      command.c_str(),
      "SWEEP %d %d %d %d",
      &startSpeed,
      &endSpeed,
      &step,
      &holdSeconds
    );

    if (parsed == 4) {

      startSweep(
        startSpeed,
        endSpeed,
        step,
        holdSeconds
      );
    }
    else {
      Serial.println("Use: SWEEP 80 255 15 5");
    }
  }

  else if (command.startsWith("RAMP ")) {

    int startSpeed;
    int endSpeed;
    int duration;

    int parsed = sscanf(
      command.c_str(),
      "RAMP %d %d %d",
      &startSpeed,
      &endSpeed,
      &duration
    );

    if (parsed == 3) {

      startRamp(
        startSpeed,
        endSpeed,
        duration
      );
    }
    else {
      Serial.println("Use: RAMP 80 220 10");
    }
  }

  else {
    Serial.println("UNKNOWN COMMAND. Type HELP.");
  }
}

// =====================================
// MAIN LOOP
// =====================================

void loop() {

  // Maintain Wi-Fi and MQTT connections without repeatedly blocking the loop.
  if (WiFi.status() != WL_CONNECTED) {
    if (millis() - lastMqttReconnectAttempt >= 5000) {
      lastMqttReconnectAttempt = millis();
      connectWiFi();
    }
  } else if (!mqttClient.connected()) {
    if (millis() - lastMqttReconnectAttempt >= 3000) {
      lastMqttReconnectAttempt = millis();
      reconnectMQTT();
    }
  } else {
    mqttClient.loop();
  }

  // Optional USB Serial commands are retained for local testing.
  if (Serial.available()) {
    String command = Serial.readStringUntil('\n');
    processCommand(command);
    publishStatus();
  }

  // RPM calculation.
  calculateRPM();

  // Sensor readings and MQTT telemetry.
  if (millis() - lastSensorTime >= sensorInterval) {
    lastSensorTime = millis();
    readVibration();
    printData();
  }

  // Automatic speed control.
  updateStressTest();
}
