#include <Arduino.h>
#include <SPI.h>
#include <driver/gpio.h>
#include "radio_diagnostics.h"
#include "rf_boot.h"

namespace Pins {
constexpr uint8_t kSclk = 18, kMiso = 19, kMosi = 23, kChipSelect = 21;
constexpr uint8_t kGdo0 = 26, kGdo2 = 27;
constexpr uint8_t kStatusLed = 25;
}

// Arduino core 3 and later ignore digitalWrite() until a pin is an output, so
// set the level directly first: the pin then never starts at the wrong level.
void setLevel(uint8_t pin, uint8_t level) {
  gpio_set_level(static_cast<gpio_num_t>(pin), level);
}
void startOutput(uint8_t pin, uint8_t level) {
  setLevel(pin, level);
  pinMode(pin, OUTPUT);
}

struct RfPins {
  void high(uint8_t pin) { setLevel(pin, HIGH); }
  void output(uint8_t pin) { pinMode(pin,OUTPUT); }
  void delayUs(uint32_t value) { delayMicroseconds(value); }
};

SPIClass radioSpi(VSPI);
struct RadioHal {
  void beginResetPins() {
    radioSpi.end();
    startOutput(Pins::kSclk, HIGH);
    startOutput(Pins::kMosi, LOW);
    pinMode(Pins::kMiso, INPUT);
  }
  void endResetPins() {
    radioSpi.begin(Pins::kSclk, Pins::kMiso, Pins::kMosi, Pins::kChipSelect);
  }
  void beginTransaction() {
    radioSpi.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
  }
  void endTransaction() { radioSpi.endTransaction(); }
  void chipSelect(bool selected) {
    digitalWrite(Pins::kChipSelect, selected ? LOW : HIGH);
  }
  uint8_t transfer(uint8_t value) { return radioSpi.transfer(value); }
  bool ready() { return digitalRead(Pins::kMiso) == LOW; }
  uint32_t nowUs() { return micros(); }
  void delayUs(uint32_t value) { delayMicroseconds(value); }
  void isolateRf() {
    RfPins pins;
    RfBoot::isolate(pins);
  }
};

void setup() {
  // PE42442 V3/V2/V1=111 is all-off. External pullups protect
  // RF selection during reset/boot, before firmware has executed.
  startOutput(Pins::kChipSelect, HIGH);
  RfPins rfPins;
  RfBoot::begin(rfPins);
  startOutput(Pins::kStatusLed, LOW);
  pinMode(Pins::kGdo0, INPUT);
  pinMode(Pins::kGdo2, INPUT);
  startOutput(Pins::kSclk, LOW);
  startOutput(Pins::kMosi, LOW);

  Serial.begin(115200);
  delay(300);
  Serial.println("ESP32 + CC1101 digital diagnostics v4 (PE42442 pin map)");
  radioSpi.begin(Pins::kSclk, Pins::kMiso, Pins::kMosi, Pins::kChipSelect);
  RadioHal hal;
  Diagnostics::Radio<RadioHal> radio(hal);
  const auto result = radio.run();
  Serial.printf("RESULT=%s PARTNUM=0x%02X VERSION=0x%02X MARCSTATE=0x%02X IOCFG0=0x%02X\n",
                Diagnostics::errorName(result.error), result.part,
                result.version, result.state, result.gdo0);
  digitalWrite(Pins::kStatusLed, result.ok() ? HIGH : LOW);
  Serial.println("RF controls commanded all-off. No RX/TX profile or command issued.");
  Serial.println("Digital check only; this is not RF or board qualification.");
}

void loop() { delay(1000); }
