# Build guide: astable_555

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 9 × 12 holes (22.9 × 30.5 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Insulated jumper A9–B5
- On the top side, lay an insulated wire from A9 to B5 (net VCC, ~18 mm). Solder both ends on the back and trim them flush.

## 3. Mount R1 – flat parts
- Insert R1 (1k, resistor, axial) from the top: pin 1 → B6 [VCC]; pin 2 → B10 [DIS].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial) from the top: pin 1 → B11 [DIS]; pin 2 → F11 [THR].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R3 – flat parts
- Insert R3 (470, resistor, axial) from the top: pin 1 → G8 [OUT]; pin 2 → G4 [LED_A].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (10nF, capacitor, radial) from the top: pin 1 → D4 [CV]; pin 2 → E4 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount C3 – low parts (IC sockets, small caps)
- Insert C3 (100nF, capacitor, radial) from the top: pin 1 → E6 [VCC]; pin 2 → E5 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount U1 – low parts (IC sockets, small caps)
- Insert U1 (NE555P, ic, dip) from the top: pin 1 → F10 [GND]; pin 2 → F9 [THR]; pin 3 → F8 [OUT]; pin 4 → F7 [VCC]; pin 5 → C7 [CV]; pin 6 → C8 [THR]; pin 7 → C9 [DIS]; pin 8 → C10 [VCC].
- Note: DIP-8 (use a socket); pins can't be bent.
- Solder all pins and trim them.

## 9. Mount D1 – small upright parts
- Insert D1 (LED, led, radial) from the top: pin 1 (K) → F3 [GND]; pin 2 (A) → G3 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 10. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → G11 [THR]; pin 2 (-) → G10 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 11. Mount J1 – connectors and controls
- Insert J1 (9V, connector, sip) from the top: pin 1 → C6 [VCC]; pin 2 → C5 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 13. Bend legs of R1
- R1 pin 1 (net VCC) at B6: bend the leg flat along B6 → C6 (1 hole). Solder it at B6, C6 and cut it just after C6.
- R1 pin 2 (net DIS) at B10: bend the leg flat along B10 → B9 → C9 (2 holes, one 90° corner). Solder it at B10, B9, C9 and cut it just after C9.

## 14. Bend legs of R2
- R2 pin 1 (net DIS) at B11: bend the leg flat along B11 → B10 (1 hole). Solder it at B11, B10 and cut it just after B10.
- R2 pin 2 (net THR) at F11: bend the leg flat along F11 → E11 → E9 (3 holes, one 90° corner). Solder it at F11, E11, E10, E9 and cut it just after E9.

## 15. Bend legs of R3
- R3 pin 1 (net OUT) at G8: bend the leg flat along G8 → F8 (1 hole). Solder it at G8, F8 and cut it just after F8.
- R3 pin 2 (net LED_A) at G4: bend the leg flat along G4 → G3 (1 hole). Solder it at G4, G3 and cut it just after G3.

## 16. Bend legs of C2
- C2 pin 1 (net CV) at D4: bend the leg flat along D4 → A4 (3 holes). Solder it at D4, C4, B4, A4 and cut it just after A4.
- C2 pin 2 (net GND) at E4: bend the leg flat along E4 → E5 (1 hole). Solder it at E4, E5 and cut it just after E5.

## 17. Bend legs of C3
- C3 pin 1 (net VCC) at E6: bend the leg flat along E6 → C6 (2 holes). Solder it at E6, D6, C6 and cut it just after C6.
- C3 pin 2 (net GND) at E5: bend the leg flat along E5 → C5 (2 holes). Solder it at E5, D5, C5 and cut it just after C5.

## 18. Bend legs of D1
- D1 pin 1 (net GND) at F3: bend the leg flat along F3 → E3 → E4 (2 holes, one 90° corner). Solder it at F3, E3, E4 and cut it just after E4.

## 19. Bend legs of C1
- C1 pin 1 (net THR) at G11: bend the leg flat along G11 → F11 (1 hole). Solder it at G11, F11 and cut it just after F11.

## 20. Solder bridges – net VCC
- Make a solder bridge between adjacent pads F7 and F6.
- Make a solder bridge between adjacent pads F6 and E6.
- Make a solder bridge between adjacent pads B6 and B5.

## 21. Bare wire – net GND
- Lay tinned bare wire flat on the back along F10 → H10 → H5 → E5 (10 holes, 25.4 mm). Solder it to every pad it crosses (F10 → G10 → H10 → H9 → H8 → H7 → H6 → H5 → G5 → F5 → E5).

## 22. Bare wire – net CV
- Lay tinned bare wire flat on the back along A4 → A7 → C7 (5 holes, 12.7 mm). Solder it to every pad it crosses (A4 → A5 → A6 → A7 → B7 → C7).

## 23. Bare wire – net THR
- Lay tinned bare wire flat on the back along F9 → D9 → D8 → C8 (4 holes, 10.2 mm). Solder it to every pad it crosses (F9 → E9 → D9 → D8 → C8).

## 24. Bare wire – net VCC
- Lay tinned bare wire flat on the back along C10 → C12 → A12 → A9 (7 holes, 17.8 mm). Solder it to every pad it crosses (C10 → C11 → C12 → B12 → A12 → A11 → A10 → A9).

## 25. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@C6, U1.8@C10, U1.4@F7, R1.1@B6, C3.1@E6
- GND: J1.2@C5, U1.1@F10, C1.2@G10, C2.2@E4, C3.2@E5, D1.1@F3
- DIS: U1.7@C9, R1.2@B10, R2.1@B11
- THR: U1.6@C8, U1.2@F9, R2.2@F11, C1.1@G11
- CV: U1.5@C7, C2.1@D4
- OUT: U1.3@F8, R3.1@G8
- LED_A: R3.2@G4, D1.2@G3
- Then check that neighbouring nets are NOT connected (especially power vs GND).
