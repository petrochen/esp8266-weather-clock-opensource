#pragma once

#include <stdint.h>

// SSD1306 begin() allocates a framebuffer even if the display does not answer.
template<class Bus>
uint8_t probeOledAddress(Bus& bus, uint8_t preferred) {
  const uint8_t alternate = preferred == 0x3D ? 0x3C : 0x3D;
  const uint8_t candidates[] = {preferred, alternate};
  for (uint8_t address : candidates) {
    bus.beginTransmission(address);
    if (bus.endTransmission() == 0) return address;
  }
  return 0;
}
