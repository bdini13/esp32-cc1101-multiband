#pragma once
#include <stdint.h>

// Power-up policy for the two PE42442 band switches.
namespace RfBoot {
constexpr uint8_t controlV3=4, inputV1=32, inputV2=33, outputV1=16, outputV2=17;
// Normal mode (VSS_EXT grounded) permits at most 25 kHz switching events.
// Guard every control write, not merely the end of a multi-pin update.
constexpr uint32_t kControlGuardUs = 50;
template<class Hal> void isolate(Hal& hal) {
  // V3 alone is NOT a universal disable: x00 selects RF4. At startup all
  // five external pullups must already hold 111. From an unknown state RF4
  // can persist briefly; this helper must never be used to gate active TX.
  const uint8_t pins[] = {controlV3, inputV1, inputV2, outputV1, outputV2};
  for (uint8_t pin : pins) {
    hal.high(pin);
    hal.delayUs(kControlGuardUs);
  }
}
template<class Hal> void begin(Hal& hal) {
  const uint8_t pins[] = {controlV3, inputV1, inputV2, outputV1, outputV2};
  // Preload all latches first: high() must work on a pin that is not yet an output.
  for (uint8_t pin : pins) hal.high(pin);
  for (uint8_t pin : pins) {
    hal.output(pin);
    hal.delayUs(kControlGuardUs);
  }
}
}
