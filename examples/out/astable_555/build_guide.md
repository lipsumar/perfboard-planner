# Build guide: astable_555

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 12 × 9 holes (30.5 × 22.9 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Insulated jumper G2–C2
- On the top side, lay an insulated wire from G2 to C2 (net CV, ~15 mm). Solder both ends on the back and trim them flush.

## 3. Mount R1 – flat parts
- Insert R1 (1k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → F8 [VCC]; pin 2 → B8 [DIS].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → B7 [DIS]; pin 2 → B4 [THR].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R3 – flat parts
- Insert R3 (470, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → G4 [OUT]; pin 2 → J4 [LED_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (10nF, capacitor, radial) from the top: pin 1 → H3 [CV]; pin 2 → H2 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount C3 – low parts (IC sockets, small caps)
- Insert C3 (100nF, capacitor, radial) from the top: pin 1 → F7 [VCC]; pin 2 → G7 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount U1 – low parts (IC sockets, small caps)
- Insert U1 (NE555P, ic, dip) from the top: pin 1 → F6 [GND]; pin 2 → F5 [THR]; pin 3 → F4 [OUT]; pin 4 → F3 [VCC]; pin 5 → C3 [CV]; pin 6 → C4 [THR]; pin 7 → C5 [DIS]; pin 8 → C6 [VCC].
- Note: DIP-8 (use a socket); pins can't be bent.
- Solder all pins and trim them.

## 9. Mount D1 – small upright parts
- Insert D1 (LED, led, radial) from the top: pin 1 (K) → J2 [GND]; pin 2 (A) → J3 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 10. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → H5 [THR]; pin 2 (-) → H6 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 11. Mount J1 – connectors and controls
- Insert J1 (9V, connector, sip) from the top: pin 1 → H8 [VCC]; pin 2 → H7 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 13. Bend legs of R1
- R1 pin 1 (net VCC) at F8: bend the leg flat along F8 → F7 (1 hole). Solder it at F8, F7 and cut it just after F7.
- R1 pin 2 (net DIS) at B8: bend the leg flat along B8 → B7 (1 hole). Solder it at B8, B7 and cut it just after B7.

## 14. Bend legs of R2
- R2 pin 1 (net DIS) at B7: bend the leg flat along B7 → A7 → A5 (3 holes, one 90° corner). Solder it at B7, A7, A6, A5 and cut it just after A5.
- R2 pin 2 (net THR) at B4: bend the leg flat along B4 → D4 → D5 (3 holes, one 90° corner). Solder it at B4, C4, D4, D5 and cut it just after D5.

## 15. Bend legs of R3
- R3 pin 1 (net OUT) at G4: bend the leg flat along G4 → F4 (1 hole). Solder it at G4, F4 and cut it just after F4.
- R3 pin 2 (net LED_A) at J4: bend the leg flat along J4 → J3 (1 hole). Solder it at J4, J3 and cut it just after J3.

## 16. Bend legs of C2
- C2 pin 1 (net CV) at H3: bend the leg flat along H3 → G3 → G2 (2 holes, one 90° corner). Solder it at H3, G3, G2 and cut it just after G2.
- C2 pin 2 (net GND) at H2: bend the leg flat along H2 → I2 → I4 (3 holes, one 90° corner). Solder it at H2, I2, I3, I4 and cut it just after I4.

## 17. Bend legs of C3
- C3 pin 1 (net VCC) at F7: bend the leg flat along F7 → C7 (3 holes). Solder it at F7, E7, D7, C7 and cut it just after C7.
- C3 pin 2 (net GND) at G7: bend the leg flat along G7 → H7 (1 hole). Solder it at G7, H7 and cut it just after H7.

## 18. Bend legs of D1
- D1 pin 1 (net GND) at J2: bend the leg flat along J2 → I2 (1 hole). Solder it at J2, I2 and cut it just after I2.

## 19. Bend legs of C1
- C1 pin 1 (net THR) at H5: bend the leg flat along H5 → F5 (2 holes). Solder it at H5, G5, F5 and cut it just after F5.
- C1 pin 2 (net GND) at H6: bend the leg flat along H6 → F6 (2 holes). Solder it at H6, G6, F6 and cut it just after F6.

## 20. Solder bridges – net GND
- Make a solder bridge between adjacent pads H7 and H6.

## 21. Solder bridges – net DIS
- Make a solder bridge between adjacent pads C5 and B5.
- Make a solder bridge between adjacent pads B5 and A5.

## 22. Solder bridges – net THR
- Make a solder bridge between adjacent pads C4 and B4.
- Make a solder bridge between adjacent pads F5 and E5.
- Make a solder bridge between adjacent pads E5 and D5.

## 23. Solder bridges – net VCC
- Make a solder bridge between adjacent pads C7 and C6.
- Make a solder bridge between adjacent pads H8 and G8.
- Make a solder bridge between adjacent pads G8 and F8.

## 24. Solder bridges – net CV
- Make a solder bridge between adjacent pads C2 and C3.

## 25. Bare wire – net GND
- Lay tinned bare wire flat on the back along I4 → I6 → H6 (3 holes, 7.6 mm). Solder it to every pad it crosses (I4 → I5 → I6 → H6).

## 26. Bare wire – net VCC
- Lay tinned bare wire flat on the back along F3 → F1 → K1 → K8 → H8 (17 holes, 43.2 mm). Solder it to every pad it crosses (F3 → F2 → F1 → G1 → H1 → I1 → J1 → K1 → K2 → K3 → K4 → K5 → K6 → K7 → K8 → J8 → I8 → H8).

## 27. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@H8, U1.8@C6, U1.4@F3, R1.1@F8, C3.1@F7
- GND: J1.2@H7, U1.1@F6, C1.2@H6, C2.2@H2, C3.2@G7, D1.1@J2
- DIS: U1.7@C5, R1.2@B8, R2.1@B7
- THR: U1.6@C4, U1.2@F5, R2.2@B4, C1.1@H5
- CV: U1.5@C3, C2.1@H3
- OUT: U1.3@F4, R3.1@G4
- LED_A: R3.2@J4, D1.2@J3
- Then check that neighbouring nets are NOT connected (especially power vs GND).
