#include "radio_diagnostics.h"
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>

struct FakeHal {
  uint32_t clock = 0;
  bool active = false, selected = false;
  bool resetPins = false;
  bool resetReadySeen = false, pendingSres = false;
  uint32_t resetHighStart = 0;
  unsigned resetFallingEdges = 0;
  int isolationCalls = 0, starts = 0, ends = 0;
  int blockedTransaction = -1;
  bool blockBeforeReset = false, blockAfterReset = false;
  bool ignoreGdoWrite = false;
  uint8_t gdo0 = 0x3F;
  int gdoReadbackOverride = -1;
  std::vector<uint8_t> parts{0x00}, versions{0x14}, states{0x01};
  size_t partIndex = 0, versionIndex = 0, stateIndex = 0;
  std::vector<std::vector<uint8_t>> transactions;

  void isolateRf() { ++isolationCalls; }
  void beginResetPins() {
    assert(!active && !selected && isolationCalls > 0);
    resetPins = true;
    resetReadySeen = false;
    resetFallingEdges = 0;
  }
  void endResetPins() {
    assert(resetPins && resetFallingEdges == 2);
    if (selected) assert(resetReadySeen);
    pendingSres = selected;
    resetPins = false;
  }
  void beginTransaction() {
    assert(!active && !resetPins && isolationCalls > 0);
    assert(!selected || pendingSres);
    active = true;
    ++starts;
    transactions.emplace_back();
  }
  void endTransaction() {
    assert(active && !selected);
    active = false;
    ++ends;
  }
  void chipSelect(bool value) {
    assert(active || resetPins);
    if (resetPins && !selected && value) {
      ++resetFallingEdges;
      if (resetFallingEdges == 2) assert(clock - resetHighStart >= 40);
    }
    if (resetPins && selected && !value) resetHighStart = clock;
    selected = value;
  }
  bool ready() {
    assert((active || resetPins) && selected);
    if (resetPins) {
      resetReadySeen = !blockBeforeReset;
      return resetReadySeen;
    }
    return starts != blockedTransaction &&
        !(blockAfterReset && starts == 1 && !transactions.back().empty());
  }
  uint32_t nowUs() { return clock++; }
  void delayUs(uint32_t value) { clock += value; }
  static uint8_t next(const std::vector<uint8_t>& values, size_t& index) {
    return values[index < values.size() ? index++ : values.size() - 1];
  }
  uint8_t transfer(uint8_t value) {
    assert(active && selected && ready());
    auto& bytes = transactions.back();
    if (pendingSres) {
      assert(bytes.empty() && value == 0x30);
      pendingSres = false;
      gdo0 = 0x3F;
    }
    bytes.push_back(value);
    if (bytes.size() == 1) return 0;
    assert(bytes.size() == 2);
    if (bytes.front() == 0x02) {
      assert(value == 0x2F);
      if (!ignoreGdoWrite) gdo0 = value;
      return 0;
    }
    assert(value == 0);
    switch (bytes.front()) {
      case 0xF0: return next(parts, partIndex);
      case 0xF1: return next(versions, versionIndex);
      case 0xF5: return next(states, stateIndex);
      case 0x82: return gdoReadbackOverride < 0 ? gdo0 : gdoReadbackOverride;
      default: assert(false); return 0xFF;
    }
  }
  void verifySafeExit() const {
    assert(!selected && !active && !resetPins && !pendingSres);
    assert(starts == ends && isolationCalls > 0);
    for (const auto& bytes : transactions) {
      // Check command position, not arbitrary data bytes. Only one fixed
      // IOCFG0 write is allowed; no RX, TX, FIFO access, or modem writes.
      if (bytes.empty()) continue;
      if (bytes.front() == 0x30) { assert(bytes.size() == 1); continue; }
      if (bytes.front() == 0x02) {
        assert(bytes.size() == 2 && bytes.back() == 0x2F);
        continue;
      }
      assert(bytes.front() == 0xF0 || bytes.front() == 0xF1 ||
             bytes.front() == 0xF5 || bytes.front() == 0x82);
      assert(bytes.size() == 2 && bytes.back() == 0);
    }
  }
};

int count = 0;
void check(const char* name, FakeHal& hal, Diagnostics::Error expected) {
  const uint32_t started = hal.clock;
  Diagnostics::Radio<FakeHal> radio(hal);
  const auto result = radio.run();
  assert(result.error == expected);
  assert(result.ok() == (expected == Diagnostics::Error::kNone));
  if (result.ok()) assert(result.gdo0 == 0x2F);
  assert(static_cast<uint32_t>(hal.clock - started) < 30000);
  hal.verifySafeExit();
  std::cout << "PASS " << ++count << ": " << name << '\n';
}

int main() {
  using E = Diagnostics::Error;
  FakeHal good;
  check("documented ID and stable IDLE", good, E::kNone);
  assert(good.transactions.size() == 11);
  assert(good.transactions[7] == (std::vector<uint8_t>{0x02, 0x2F}));
  assert(good.transactions[8] == (std::vector<uint8_t>{0x82, 0x00}));
  assert(good.gdo0 == 0x2F);
  assert(good.partIndex == 1 && good.versionIndex == 1 && good.stateIndex == 1);
  check("repeat run safely re-isolates", good, E::kNone);
  assert(good.isolationCalls == 2);
  FakeHal low; low.parts = {0}; low.versions = {0};
  check("stuck-low bus rejected", low, E::kUnreviewedVersion);
  FakeHal high; high.parts = {0xFF}; high.versions = {0xFF};
  check("all-ones response rejected", high, E::kUnexpectedPart);
  FakeHal wrong; wrong.parts = {0x01};
  check("wrong part rejected", wrong, E::kUnexpectedPart);
  FakeHal old; old.versions = {0x04};
  check("older version held for review", old, E::kUnreviewedVersion);
  FakeHal unstable; unstable.versions = {0x14, 0x15};
  check("inconsistent version rejected", unstable, E::kUnstableIdentity);
  FakeHal unstablePart; unstablePart.parts = {0, 0, 1};
  check("third identity read mismatch rejected", unstablePart, E::kUnstableIdentity);
  FakeHal resetTimeout; resetTimeout.blockBeforeReset = true;
  check("SO stuck high before SRES", resetTimeout, E::kResetTimeout);
  assert(resetTimeout.transactions.empty());
  FakeHal afterReset; afterReset.blockAfterReset = true;
  check("SO stuck high after SRES", afterReset, E::kResetTimeout);
  FakeHal readTimeout; readTimeout.blockedTransaction = 3;
  check("status read readiness timeout", readTimeout, E::kReadTimeout);
  FakeHal stateTimeout; stateTimeout.blockedTransaction = 10;
  check("state read readiness timeout", stateTimeout, E::kReadTimeout);
  FakeHal writeTimeout; writeTimeout.blockedTransaction = 8;
  check("fixed GDO0 write readiness timeout", writeTimeout, E::kQuietWriteTimeout);
  assert(writeTimeout.transactions.back().empty());
  FakeHal quietReadTimeout; quietReadTimeout.blockedTransaction = 9;
  check("GDO0 readback readiness timeout", quietReadTimeout, E::kReadTimeout);
  FakeHal ignoredWrite; ignoredWrite.ignoreGdoWrite = true;
  check("ignored GDO0 write detected", ignoredWrite, E::kQuietReadbackMismatch);
  FakeHal corruptedReadback; corruptedReadback.gdoReadbackOverride = 0x6F;
  check("inverted GDO0 output rejected", corruptedReadback, E::kQuietReadbackMismatch);
  FakeHal notIdle; notIdle.states = {0x13};
  check("non-IDLE state times out", notIdle, E::kIdleTimeout);
  FakeHal reserved; reserved.states = {0xE1};
  check("reserved state bits rejected", reserved, E::kIdleTimeout);
  FakeHal transition; transition.states = {1, 0, 1, 1};
  check("requires two consecutive IDLE reads", transition, E::kNone);
  assert(transition.stateIndex == 4);
  FakeHal wrap; wrap.clock = UINT32_MAX - 100; wrap.blockedTransaction = 2;
  check("readiness deadline across micros wrap", wrap, E::kReadTimeout);
  FakeHal idleWrap; idleWrap.clock = UINT32_MAX - 200; idleWrap.states = {0};
  check("IDLE deadline across micros wrap", idleWrap, E::kIdleTimeout);
  FakeHal resetWrap; resetWrap.clock = UINT32_MAX - 100;
  resetWrap.blockBeforeReset = true;
  check("manual-reset deadline across micros wrap", resetWrap, E::kResetTimeout);
  FakeHal recovered; recovered.ignoreGdoWrite = true;
  check("initial diagnostic failure", recovered, E::kQuietReadbackMismatch);
  recovered.ignoreGdoWrite = false;
  check("recovery reruns reset and verified fixed write", recovered, E::kNone);
  assert(recovered.isolationCalls == 2);
  for (int transaction = 2; transaction <= 11; ++transaction) {
    FakeHal blocked; blocked.blockedTransaction = transaction;
    check("every post-reset transaction cleans up on timeout", blocked,
          transaction == 8 ? E::kQuietWriteTimeout : E::kReadTimeout);
  }
  for (int value = 0; value <= 255; ++value) {
    if (value != 0x2F) {
      FakeHal badReadback; badReadback.gdoReadbackOverride = value;
      Diagnostics::Radio<FakeHal> radio(badReadback);
      assert(radio.run().error == E::kQuietReadbackMismatch);
      badReadback.verifySafeExit();
    }
    if (value != 0x14) {
      FakeHal badVersion; badVersion.versions = {static_cast<uint8_t>(value)};
      Diagnostics::Radio<FakeHal> radio(badVersion);
      assert(radio.run().error == E::kUnreviewedVersion);
      // No fixed configuration write is permitted before reviewed identity.
      assert(badVersion.transactions.size() == 7);
      badVersion.verifySafeExit();
    }
  }
  std::cout << "PASS: all 255 incorrect IOCFG0 bytes and 255 unreviewed versions rejected.\n";
  std::cout << count << " fault-injection scenarios passed; no hardware exercised.\n";
}
