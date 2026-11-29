# Build guide: led_resistor

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 7 × 5 holes (17.8 × 12.7 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (330, resistor, axial) from the top: pin 1 → F2 [VCC]; pin 2 → B2 [N_LED].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 3. Mount D1 – small upright parts
- Insert D1 (LED red, led, radial) from the top: pin 1 (K) → C4 [GND]; pin 2 (A) → C3 [N_LED].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount J1 – connectors and controls
- Insert J1 (PWR, connector, sip) from the top: pin 1 → E3 [VCC]; pin 2 → E4 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 5. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 6. Bend legs of R1
- R1 pin 1 (net VCC) at F2: bend the leg flat along F2 → F3 → E3 (2 holes, one 90° corner). Solder it at F2, F3, E3 and cut it just after E3.

## 7. Bend legs of D1
- D1 pin 1 (net GND) at C4: bend the leg flat along C4 → E4 (2 holes). Solder it at C4, D4, E4 and cut it just after E4.
- D1 pin 2 (net N_LED) at C3: bend the leg flat along C3 → C2 → B2 (2 holes, one 90° corner). Solder it at C3, C2, B2 and cut it just after B2.

## 8. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@E3, R1.1@F2
- N_LED: R1.2@B2, D1.2@C3
- GND: D1.1@C4, J1.2@E4
- Then check that neighbouring nets are NOT connected (especially power vs GND).
