// Runs the real main.cpp against a stand-in for Arduino core 3 and later, which
// ignores digitalWrite() until a pin is an output. No pin may start at a wrong level.
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <map>
#include <vector>

enum { LOW, HIGH };
enum { INPUT = 1, OUTPUT = 3, MSBFIRST = 1, SPI_MODE0 = 0, VSPI = 3 };
enum gpio_num_t : int {};

struct Pin {
  bool output = false;
  uint32_t level = LOW;
  std::vector<uint32_t> driven;  // Every level seen outside the chip, in order.
};
std::map<int, Pin> pins;

void gpio_set_level(gpio_num_t number, uint32_t level) {
  Pin& pin = pins[number];
  pin.level = level;
  if (pin.output) pin.driven.push_back(level);
}
void pinMode(uint8_t number, uint8_t mode) {
  Pin& pin = pins[number];
  pin.output = mode == OUTPUT;
  if (pin.output) pin.driven.push_back(pin.level);
}
void digitalWrite(uint8_t number, uint8_t level) {
  if (pins[number].output) gpio_set_level(static_cast<gpio_num_t>(number), level);
}
int digitalRead(uint8_t) { return LOW; }  // The radio always reports ready.
uint32_t now = 0;
uint32_t micros() { return ++now; }
void delayMicroseconds(uint32_t us) { now += us; }
void delay(uint32_t ms) { now += 1000 * ms; }

struct SPISettings { SPISettings(uint32_t, uint8_t, uint8_t) {} };
struct SPIClass {
  explicit SPIClass(int) {}
  void begin(int, int, int, int) {}
  void end() { pins[18] = pins[23] = Pin(); }  // Hands SCLK and MOSI back unset.
  void beginTransaction(SPISettings) {}
  void endTransaction() {}
  uint8_t transfer(uint8_t) { return 0; }
};
struct SerialPort {
  void begin(unsigned long) {}
  void println(const char*) {}
  void printf(const char*, ...) {}
} Serial;

#include "../src/main.cpp"

int main() {
  setup();
  for (int number : {4, 32, 33, 16, 17}) {  // Band switches: isolated throughout.
    assert(pins[number].output);
    for (uint32_t level : pins[number].driven) assert(level == HIGH);
  }
  assert(pins[Pins::kChipSelect].driven.front() == HIGH);
  assert(pins[Pins::kStatusLed].driven.front() == LOW);
  // TI's manual reset needs SCLK high and SI low from the start.
  assert(pins[Pins::kSclk].driven.front() == HIGH);
  assert(pins[Pins::kMosi].driven.front() == LOW);
  std::puts("PASS: no output starts at a wrong level, also on Arduino core 3 and later.");
}
