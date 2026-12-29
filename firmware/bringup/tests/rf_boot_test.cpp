#include "rf_boot.h"
#include <cassert>
#include <cstdio>
#include <utility>
#include <vector>
struct FakePins {
  std::vector<std::pair<char,uint32_t>> calls;
  void high(uint8_t p) {calls.emplace_back('H',p);}
  void output(uint8_t p) {calls.emplace_back('O',p);}
  void delayUs(uint32_t us) {calls.emplace_back('D',us);}
};
int main() {
  FakePins hal;
  RfBoot::begin(hal);
  const uint8_t expected[]={4,32,33,16,17};
  assert(RfBoot::kControlGuardUs >= 40);
  assert(hal.calls.size()==15);
  for(unsigned i=0;i<5;++i) {
    assert(hal.calls[i].first=='H' && hal.calls[i].second==expected[i]);
    assert(hal.calls[5+2*i].first=='O' && hal.calls[5+2*i].second==expected[i]);
    assert(hal.calls[6+2*i].first=='D' && hal.calls[6+2*i].second>=40);
  }
  hal.calls.clear();RfBoot::isolate(hal);
  assert(hal.calls.size()==10);
  for(unsigned i=0;i<5;++i) {
    assert(hal.calls[2*i].first=='H' && hal.calls[2*i].second==expected[i]);
    assert(hal.calls[1+2*i].first=='D' && hal.calls[1+2*i].second>=40);
  }
  std::puts("PASS: RF boot pin map, preload-before-output, V3-first and guarded re-isolation.");
}
