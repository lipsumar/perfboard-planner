# Build guide: led_resistor

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 4 × 8 holes (10.2 × 20.3 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (330, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → C7 [VCC]; pin 2 → C4 [N_LED].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount D1 – small upright parts
- Insert D1 (LED red, led, radial) from the top: pin 1 (K) → B3 [GND]; pin 2 (A) → C3 [N_LED].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 4. Mount J1 – connectors and controls
- Insert J1 (PWR, connector, sip) from the top: pin 1 → B7 [VCC]; pin 2 → B6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 5. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 6. Bend legs of R1
- R1 pin 1 (net VCC) at C7: bend the leg flat along C7 → B7 (1 hole). Solder it at C7, B7 and cut it just after B7.
- R1 pin 2 (net N_LED) at C4: bend the leg flat along C4 → C3 (1 hole). Solder it at C4, C3 and cut it just after C3.

## 7. Bend legs of D1
- D1 pin 1 (net GND) at B3: bend the leg flat along B3 → B5 (2 holes). Solder it at B3, B4, B5 and cut it just after B5.

## 8. Solder bridges – net GND
- Make a solder bridge between adjacent pads B6 and B5.

## 9. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@B7, R1.1@C7
- N_LED: R1.2@C4, D1.2@C3
- GND: D1.1@B3, J1.2@B6
- Then check that neighbouring nets are NOT connected (especially power vs GND).
