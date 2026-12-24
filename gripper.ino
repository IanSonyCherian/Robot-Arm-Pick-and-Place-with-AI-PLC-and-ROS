// Block E: ESP32 gripper controller (Wokwi). Servo = gripper, pushbutton = contact sensor.
#include <ESP32Servo.h>

const int SERVO_PIN = 18, CONTACT_PIN = 4, LED_PIN = 2;
const int OPEN_DEG = 10, CLOSED_DEG = 100, STEP_DEG = 2;
const uint32_t LOOP_US = 10000;   // 100 Hz control loop
const uint32_t DEBOUNCE_MS = 20;

enum State { OPEN, CLOSING, HOLDING, EMPTY, OPENING, FAULT };
const char* NAMES[] = {"OPEN", "CLOSING", "HOLDING", "EMPTY", "OPENING", "FAULT"};

Servo grip;
State state = OPEN;
int angle = OPEN_DEG;
bool contact = false;
uint32_t nextTick = 0;

volatile bool contactEdge = false;     // set in the interrupt, read in the loop
volatile uint32_t contactEdgeMs = 0;
uint32_t closingStartMs = 0;
unsigned long overruns = 0;       // cycles that started too late

void IRAM_ATTR onContact() {           // keep interrupts short: record, don't act
  contactEdge = true;
  contactEdgeMs = millis();
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(5);                // readStringUntil must not block the loop
  pinMode(CONTACT_PIN, INPUT_PULLUP); // button to GND: pressed = LOW
  pinMode(LED_PIN, OUTPUT);
  attachInterrupt(digitalPinToInterrupt(CONTACT_PIN), onContact, CHANGE);
  grip.attach(SERVO_PIN, 500, 2400);   // pulse width range in microseconds
  grip.write(angle);
  nextTick = micros();
  Serial.println("READY");
}

void readCommand() {
  if (!Serial.available()) return;
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toUpperCase();
  if (cmd == "CLOSE" && state == OPEN) { state = CLOSING; closingStartMs = millis(); }
  else if (cmd == "OPEN" && state != FAULT) state = OPENING;
  else if (cmd == "STATUS")
    Serial.printf("%s angle=%d contact=%d overruns=%lu\n", NAMES[state], angle, contact, overruns);
  else if (cmd == "RESET" && state == FAULT) state = OPENING;
  else Serial.println("ERR");
}

void updateContact() {                 // debounce: accept the level 20 ms after the last edge
  if (contactEdge && millis() - contactEdgeMs >= DEBOUNCE_MS) {
    contactEdge = false;
    contact = digitalRead(CONTACT_PIN) == LOW;
  }
}

void step() {

  switch (state) {
    case CLOSING:
      if (contact) state = HOLDING;
      else if (millis() - closingStartMs > 2000) state = FAULT;   // jammed
      else if (angle >= CLOSED_DEG) state = EMPTY;   // closed on nothing = missed grasp
      else angle += STEP_DEG;
      break;
    case OPENING:
      if (angle <= OPEN_DEG) state = OPEN;
      else angle -= STEP_DEG;
      break;
    default:
      break;
  }
  static int sent = -1;              // last angle sent to the servo
  static uint32_t sentMs = 0;
  if (angle != sent && millis() - sentMs > 20) {   // at most one write per PWM period
    grip.write(angle);
    sent = angle;
    sentMs = millis();
  }
  digitalWrite(LED_PIN, state == HOLDING);
}

void loop() {
  if ((int32_t)(micros() - nextTick) < 0) return; // not time yet (wrap-safe)
  nextTick += LOOP_US;
  if ((int32_t)(micros() - nextTick) >= 0) overruns++;
  readCommand();
  updateContact();
  step();
}
