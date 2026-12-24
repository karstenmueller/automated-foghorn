# Firmware on an emulated Pico

`test-firmware.mjs` runs the built `foghorn.uf2` on rp2040js, an RP2040
emulator, and checks the relay output GP15 and the LED GP16 while it drives
the switch inputs GP2–GP5 and the coil sense input GP14. CI runs it after the
firmware build (job "Build foghorn.uf2").

```sh
cd tools/emu
npm ci
node test-firmware.mjs ../../firmware/build/foghorn.uf2
```

The relay coil and the sense transistor Q2 are modelled at the pins: while
GP15 is high, COIL− is at ground, Q2 is off and GP14 reads high; a pressed
manual button or a missing relay does the same. About 15 minutes of emulated
time run in a few seconds.

Checks: no blast at Off and a 50 ms heartbeat every 5 s; the blast lengths of
every position; the first signal 1 s after power-up and then every 110 s; the
blink code between signals; a manual press skips the next automatic signal; a
stuck button makes the LED flicker after 15 s and stops when released; a
missing relay makes it flicker 15 s after the last signal;
switching to Off ends a prolonged blast within about 1 s.

`bootrom.js` is the RP2040 B1 boot ROM (BSD-3-Clause, Raspberry Pi Ltd), as
packaged in the rp2040js demo (MIT).
