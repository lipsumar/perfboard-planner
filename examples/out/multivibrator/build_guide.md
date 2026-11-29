# Build guide: multivibrator

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 9 × 12 holes (22.9 × 30.5 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (470, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → D4 [K1]; pin 2 → G4 [COLL1].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount R2 – flat parts
- Insert R2 (47k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → B8 [VCC]; pin 2 → E8 [BASE1].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R3 – flat parts
- Insert R3 (47k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → D7 [VCC]; pin 2 → G7 [BASE2].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R4 – flat parts
- Insert R4 (470, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → D11 [K2]; pin 2 → G11 [COLL2].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 6. Mount D1 – small upright parts
- Insert D1 (LED red, led, radial) from the top: pin 1 (K) → C4 [K1]; pin 2 (A) → C5 [VCC].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 7. Mount D2 – small upright parts
- Insert D2 (LED green, led, radial) from the top: pin 1 (K) → C10 [K2]; pin 2 (A) → C9 [VCC].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 8. Mount Q1 – small upright parts
- Insert Q1 (BC547, transistor, to92) from the top: pin 1 (C) → G5 [COLL1]; pin 2 (B) → F5 [BASE1]; pin 3 (E) → E5 [GND].
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount Q2 – small upright parts
- Insert Q2 (BC547, transistor, to92) from the top: pin 1 (C) → H8 [COLL2]; pin 2 (B) → H7 [BASE2]; pin 3 (E) → H6 [GND].
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → G3 [COLL1]; pin 2 (-) → H3 [BASE2].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 11. Mount C2 – tall parts
- Insert C2 (10uF, electrolytic, radial) from the top: pin 1 (+) → H9 [COLL2]; pin 2 (-) → G9 [BASE1].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 12. Mount J1 – connectors and controls
- Insert J1 (PWR, connector, sip) from the top: pin 1 → B6 [VCC]; pin 2 → C6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 13. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 14. Bend legs of R1
- R1 pin 1 (net K1) at D4: bend the leg flat along D4 → C4 (1 hole). Solder it at D4, C4 and cut it just after C4.
- R1 pin 2 (net COLL1) at G4: bend the leg flat along G4 → G3 (1 hole). Solder it at G4, G3 and cut it just after G3.

## 15. Bend legs of R2
- R2 pin 1 (net VCC) at B8: bend the leg flat along B8 → B6 (2 holes). Solder it at B8, B7, B6 and cut it just after B6.
- R2 pin 2 (net BASE1) at E8: bend the leg flat along E8 → E12 (4 holes). Solder it at E8, E9, E10, E11, E12 and cut it just after E12.

## 16. Bend legs of R3
- R3 pin 1 (net VCC) at D7: bend the leg flat along D7 → B7 (2 holes). Solder it at D7, C7, B7 and cut it just after B7.
- R3 pin 2 (net BASE2) at G7: bend the leg flat along G7 → I7 → I5 (4 holes, one 90° corner). Solder it at G7, H7, I7, I6, I5 and cut it just after I5.

## 17. Bend legs of R4
- R4 pin 1 (net K2) at D11: bend the leg flat along D11 → C11 → C10 (2 holes, one 90° corner). Solder it at D11, C11, C10 and cut it just after C10.

## 18. Bend legs of D1
- D1 pin 2 (net VCC) at C5: bend the leg flat along C5 → B5 → B6 (2 holes, one 90° corner). Solder it at C5, B5, B6 and cut it just after B6.

## 19. Bend legs of D2
- D2 pin 2 (net VCC) at C9: bend the leg flat along C9 → B9 → B8 (2 holes, one 90° corner). Solder it at C9, B9, B8 and cut it just after B8.

## 20. Bend legs of Q1
- Q1 pin 1 (net COLL1) at G5: bend the leg flat along G5 → G4 (1 hole). Solder it at G5, G4 and cut it just after G4.
- Q1 pin 2 (net BASE1) at F5: bend the leg flat along F5 → F3 (2 holes). Solder it at F5, F4, F3 and cut it just after F3.
- Q1 pin 3 (net GND) at E5: bend the leg flat along E5 → E6 → D6 (2 holes, one 90° corner). Solder it at E5, E6, D6 and cut it just after D6.

## 21. Bend legs of Q2
- Q2 pin 1 (net COLL2) at H8: bend the leg flat along H8 → H9 (1 hole). Solder it at H8, H9 and cut it just after H9.
- Q2 pin 2 (net BASE2) at H7: bend the leg flat along H7 → G7 (1 hole). Solder it at H7, G7 and cut it just after G7.
- Q2 pin 3 (net GND) at H6: bend the leg flat along H6 → F6 (2 holes). Solder it at H6, G6, F6 and cut it just after F6.

## 22. Bend legs of C1
- C1 pin 2 (net BASE2) at H3: bend the leg flat along H3 → H5 → I5 (3 holes, one 90° corner). Solder it at H3, H4, H5, I5 and cut it just after I5.

## 23. Bend legs of C2
- C2 pin 1 (net COLL2) at H9: bend the leg flat along H9 → H11 → G11 (3 holes, one 90° corner). Solder it at H9, H10, H11, G11 and cut it just after G11.
- C2 pin 2 (net BASE1) at G9: bend the leg flat along G9 → E9 → E8 (3 holes, one 90° corner). Solder it at G9, F9, E9, E8 and cut it just after E8.

## 24. Solder bridges – net GND
- Make a solder bridge between adjacent pads D6 and C6.
- Make a solder bridge between adjacent pads F6 and E6.

## 25. Bare wire – net BASE1
- Lay tinned bare wire flat on the back along F3 → A3 → A12 → E12 (18 holes, 45.7 mm). Solder it to every pad it crosses (F3 → E3 → D3 → C3 → B3 → A3 → A4 → A5 → A6 → A7 → A8 → A9 → A10 → A11 → A12 → B12 → C12 → D12 → E12).

## 26. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@B6, D1.2@C5, D2.2@C9, R2.1@B8, R3.1@D7
- GND: J1.2@C6, Q1.3@E5, Q2.3@H6
- K1: D1.1@C4, R1.1@D4
- K2: D2.1@C10, R4.1@D11
- COLL1: Q1.1@G5, R1.2@G4, C1.1@G3
- COLL2: Q2.1@H8, R4.2@G11, C2.1@H9
- BASE2: C1.2@H3, Q2.2@H7, R3.2@G7
- BASE1: C2.2@G9, Q1.2@F5, R2.2@E8
- Then check that neighbouring nets are NOT connected (especially power vs GND).
