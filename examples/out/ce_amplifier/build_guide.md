# Build guide: ce_amplifier

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 11 × 10 holes (27.9 × 25.4 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (47k, resistor, axial) from the top: pin 1 → J5 [VCC]; pin 2 → F5 [BASE].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial) from the top: pin 1 → D4 [BASE]; pin 2 → D8 [GND].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R3 – flat parts
- Insert R3 (4k7, resistor, axial) from the top: pin 1 → J4 [VCC]; pin 2 → F4 [COLL].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R4 – flat parts
- Insert R4 (1k, resistor, axial) from the top: pin 1 → F9 [EMIT]; pin 2 → B9 [GND].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount Q1 – small upright parts
- Insert Q1 (BC547, transistor, to92) from the top: pin 1 (C) → E4 [COLL]; pin 2 (B) → E5 [BASE]; pin 3 (E) → E6 [EMIT].
- Leave pin 1 and pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 7. Mount C1 – tall parts
- Insert C1 (1uF, electrolytic, radial) from the top: pin 1 (+) → C6 [BASE]; pin 2 (-) → B6 [IN].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 8. Mount C2 – tall parts
- Insert C2 (10uF, electrolytic, radial) from the top: pin 1 (+) → E3 [COLL]; pin 2 (-) → F3 [OUT].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 9. Mount C3 – tall parts
- Insert C3 (47uF, electrolytic, radial) from the top: pin 1 (+) → F8 [EMIT]; pin 2 (-) → F7 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~6.3 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount J1 – connectors and controls
- Insert J1 (IN, connector, sip) from the top: pin 1 → B8 [IN]; pin 2 → C8 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 11. Mount J2 – connectors and controls
- Insert J2 (OUT, connector, sip) from the top: pin 1 → G3 [OUT]; pin 2 → H3 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Mount J3 – connectors and controls
- Insert J3 (PWR, connector, sip) from the top: pin 1 → I6 [VCC]; pin 2 → H6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 13. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 14. Bend legs of R1
- R1 pin 1 (net VCC) at J5: bend the leg flat along J5 → J6 → I6 (2 holes, one 90° corner). Solder it at J5, J6, I6 and cut it just after I6.
- R1 pin 2 (net BASE) at F5: bend the leg flat along F5 → E5 (1 hole). Solder it at F5, E5 and cut it just after E5.

## 15. Bend legs of R2
- R2 pin 1 (net BASE) at D4: bend the leg flat along D4 → D6 → C6 (3 holes, one 90° corner). Solder it at D4, D5, D6, C6 and cut it just after C6.
- R2 pin 2 (net GND) at D8: bend the leg flat along D8 → C8 (1 hole). Solder it at D8, C8 and cut it just after C8.

## 16. Bend legs of R3
- R3 pin 1 (net VCC) at J4: bend the leg flat along J4 → J5 (1 hole). Solder it at J4, J5 and cut it just after J5.
- R3 pin 2 (net COLL) at F4: bend the leg flat along F4 → E4 (1 hole). Solder it at F4, E4 and cut it just after E4.

## 17. Bend legs of R4
- R4 pin 1 (net EMIT) at F9: bend the leg flat along F9 → F8 (1 hole). Solder it at F9, F8 and cut it just after F8.
- R4 pin 2 (net GND) at B9: bend the leg flat along B9 → C9 → C8 (2 holes, one 90° corner). Solder it at B9, C9, C8 and cut it just after C8.

## 18. Bend legs of Q1
- Q1 pin 1 (net COLL) at E4: bend the leg flat along E4 → E3 (1 hole). Solder it at E4, E3 and cut it just after E3.
- Q1 pin 2 (net BASE) at E5: bend the leg flat along E5 → D5 (1 hole). Solder it at E5, D5 and cut it just after D5.

## 19. Bend legs of C1
- C1 pin 2 (net IN) at B6: bend the leg flat along B6 → B8 (2 holes). Solder it at B6, B7, B8 and cut it just after B8.

## 20. Bend legs of C2
- C2 pin 2 (net OUT) at F3: bend the leg flat along F3 → G3 (1 hole). Solder it at F3, G3 and cut it just after G3.

## 21. Bend legs of C3
- C3 pin 1 (net EMIT) at F8: bend the leg flat along F8 → E8 → E6 (3 holes, one 90° corner). Solder it at F8, E8, E7, E6 and cut it just after E6.
- C3 pin 2 (net GND) at F7: bend the leg flat along F7 → G7 → G9 (3 holes, one 90° corner). Solder it at F7, G7, G8, G9 and cut it just after G9.

## 22. Solder bridges – net GND
- Make a solder bridge between adjacent pads H6 and H7.
- Make a solder bridge between adjacent pads H7 and G7.

## 23. Bare wire – net GND
- Lay tinned bare wire flat on the back along G9 → G10 → C10 → C9 (6 holes, 15.2 mm). Solder it to every pad it crosses (G9 → G10 → F10 → E10 → D10 → C10 → C9).

## 24. Bare wire – net GND
- Lay tinned bare wire flat on the back along H3 → H6 (3 holes, 7.6 mm). Solder it to every pad it crosses (H3 → H4 → H5 → H6).

## 25. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J3.1@I6, R1.1@J5, R3.1@J4
- GND: J3.2@H6, J1.2@C8, J2.2@H3, R2.2@D8, R4.2@B9, C3.2@F7
- IN: J1.1@B8, C1.2@B6
- BASE: C1.1@C6, R1.2@F5, R2.1@D4, Q1.2@E5
- COLL: Q1.1@E4, R3.2@F4, C2.1@E3
- EMIT: Q1.3@E6, R4.1@F9, C3.1@F8
- OUT: C2.2@F3, J2.1@G3
- Then check that neighbouring nets are NOT connected (especially power vs GND).
