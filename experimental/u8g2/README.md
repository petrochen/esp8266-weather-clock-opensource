# Experimental U8g2 clock face

The large time digits use the Logisoso 20 numeric font on both the clock-only and combined time/weather screens. The SSD1306 driver, captions and weather text use the existing Adafruit GFX drawing code. See [the clock drawing code](../../firmware/weather_clock/display.cpp).

## Build with PlatformIO

From the repository root on the `dev/u8g2-clock` branch, run:

```sh
pio run -e esp01s_u8g2
```

The output is `.pio/build/esp01s_u8g2/firmware.bin`. This environment selects `eagle.flash.1m.ld` (1 MiB flash, FS:none), DIO mode, an 80 MHz CPU and the pinned U8g2 for Adafruit GFX adapter.

## Try the hardware-tested image

[Download the tested firmware](https://raw.githubusercontent.com/petrochen/esp8266-weather-clock-opensource/dev/u8g2-clock/experimental/u8g2/weather_clock-1.11.1-u8g2.1.bin) · [SHA-256 checksum](SHA256SUMS)

The file is the original **481,616-byte Arduino CLI build** installed on our ESP-01S clock. The PlatformIO command above builds the same clock-face variant with its own compiler settings. The clock reports version `1.11.1-u8g2.1`.

Our clock was already running the **FS:none** layout before we uploaded this binary via **Update → Local file → Firmware**. Its original 64 KiB FS installation running stock v1.11.1 had a 479,232-byte limit for an uncompressed upload. The downloadable BIN exceeds that initial limit. [Hardware test and layout transition](https://github.com/petrochen/esp8266-weather-clock-opensource/discussions/20#discussioncomment-20231213)
