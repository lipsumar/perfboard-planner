# Build guide: astable_555

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 13 × 11 holes (33.0 × 27.9 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Insulated jumper G4–G8
- On the top side, lay an insulated wire from G4 to G8 (net VCC, ~15 mm). Solder both ends on the back and trim them flush.

## 3. Mount R1 – flat parts
- Insert R1 (1k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → G10 [VCC]; pin 2 → C10 [DIS].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → B8 [DIS]; pin 2 → B5 [THR].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R3 – flat parts
- Insert R3 (470, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → G5 [OUT]; pin 2 → K5 [LED_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (10nF, capacitor, radial) from the top: pin 1 → F3 [CV]; pin 2 → G3 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount C3 – low parts (IC sockets, small caps)
- Insert C3 (100nF, capacitor, radial) from the top: pin 1 → F8 [VCC]; pin 2 → F9 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount U1 – low parts (IC sockets, small caps)
- Insert U1 (NE555P, ic, dip) from the top: pin 1 → F7 [GND]; pin 2 → F6 [THR]; pin 3 → F5 [OUT]; pin 4 → F4 [VCC]; pin 5 → C4 [CV]; pin 6 → C5 [THR]; pin 7 → C6 [DIS]; pin 8 → C7 [VCC].
- Note: DIP-8 (use a socket); pins can't be bent.
- Solder all pins and trim them.

## 9. Mount D1 – small upright parts
- Insert D1 (LED, led, radial) from the top: pin 1 (K) → K2 [GND]; pin 2 (A) → K3 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 10. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → H6 [THR]; pin 2 (-) → H7 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 11. Mount J1 – connectors and controls
- Insert J1 (9V, connector, sip) from the top: pin 1 → I9 [VCC]; pin 2 → I8 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 13. Bend legs of R1
- R1 pin 1 (net VCC) at G10: bend the leg flat along G10 → E10 → E8 (4 holes, one 90° corner). Solder it at G10, F10, E10, E9, E8 and cut it just after E8.
- R1 pin 2 (net DIS) at C10: bend the leg flat along C10 → B10 → B8 (3 holes, one 90° corner). Solder it at C10, B10, B9, B8 and cut it just after B8.

## 14. Bend legs of R2
- R2 pin 1 (net DIS) at B8: bend the leg flat along B8 → B6 → D6 (4 holes, one 90° corner). Solder it at B8, B7, B6, C6, D6 and cut it just after D6.
- R2 pin 2 (net THR) at B5: bend the leg flat along B5 → E5 → E6 (4 holes, one 90° corner). Solder it at B5, C5, D5, E5, E6 and cut it just after E6.

## 15. Bend legs of R3
- R3 pin 1 (net OUT) at G5: bend the leg flat along G5 → F5 (1 hole). Solder it at G5, F5 and cut it just after F5.
- R3 pin 2 (net LED_A) at K5: bend the leg flat along K5 → K3 (2 holes). Solder it at K5, K4, K3 and cut it just after K3.

## 16. Bend legs of C2
- C2 pin 1 (net CV) at F3: bend the leg flat along F3 → C3 (3 holes). Solder it at F3, E3, D3, C3 and cut it just after C3.
- C2 pin 2 (net GND) at G3: bend the leg flat along G3 → I3 → I4 (3 holes, one 90° corner). Solder it at G3, H3, I3, I4 and cut it just after I4.

## 17. Bend legs of C3
- C3 pin 1 (net VCC) at F8: bend the leg flat along F8 → C8 (3 holes). Solder it at F8, E8, D8, C8 and cut it just after C8.
- C3 pin 2 (net GND) at F9: bend the leg flat along F9 → H9 → H8 (3 holes, one 90° corner). Solder it at F9, G9, H9, H8 and cut it just after H8.

## 18. Bend legs of D1
- D1 pin 1 (net GND) at K2: bend the leg flat along K2 → I2 → I3 (3 holes, one 90° corner). Solder it at K2, J2, I2, I3 and cut it just after I3.

## 19. Bend legs of C1
- C1 pin 1 (net THR) at H6: bend the leg flat along H6 → F6 (2 holes). Solder it at H6, G6, F6 and cut it just after F6.
- C1 pin 2 (net GND) at H7: bend the leg flat along H7 → F7 (2 holes). Solder it at H7, G7, F7 and cut it just after F7.

## 20. Solder bridges – net GND
- Make a solder bridge between adjacent pads I8 and H8.
- Make a solder bridge between adjacent pads H8 and H7.

## 21. Solder bridges – net DIS
- Make a solder bridge between adjacent pads C6 and D6.

## 22. Solder bridges – net THR
- Make a solder bridge between adjacent pads C5 and B5.
- Make a solder bridge between adjacent pads F6 and E6.

## 23. Solder bridges – net CV
- Make a solder bridge between adjacent pads C3 and C4.

## 24. Solder bridges – net VCC
- Make a solder bridge between adjacent pads C8 and C7.
- Make a solder bridge between adjacent pads F4 and G4.
- Make a solder bridge between adjacent pads G8 and F8.

## 25. Bare wire – net GND
- Lay tinned bare wire flat on the back along I4 → I8 (4 holes, 10.2 mm). Solder it to every pad it crosses (I4 → I5 → I6 → I7 → I8).

## 26. Bare wire – net VCC
- Lay tinned bare wire flat on the back along I9 → I10 → G10 (3 holes, 7.6 mm). Solder it to every pad it crosses (I9 → I10 → H10 → G10).

## 27. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@I9, U1.8@C7, U1.4@F4, R1.1@G10, C3.1@F8
- GND: J1.2@I8, U1.1@F7, C1.2@H7, C2.2@G3, C3.2@F9, D1.1@K2
- DIS: U1.7@C6, R1.2@C10, R2.1@B8
- THR: U1.6@C5, U1.2@F6, R2.2@B5, C1.1@H6
- CV: U1.5@C4, C2.1@F3
- OUT: U1.3@F5, R3.1@G5
- LED_A: R3.2@K5, D1.2@K3
- Then check that neighbouring nets are NOT connected (especially power vs GND).
