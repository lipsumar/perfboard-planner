# Build guide: ce_amplifier

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 9 × 13 holes (22.9 × 33.0 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (47k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → C8 [VCC]; pin 2 → F8 [BASE].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → C4 [BASE]; pin 2 → F4 [GND].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R3 – flat parts
- Insert R3 (4k7, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → B12 [VCC]; pin 2 → B9 [COLL].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 5. Mount Q1 – small upright parts
- Insert Q1 (BC547, transistor, to92) from the top: pin 1 (C) → D7 [COLL]; pin 2 (B) → E7 [BASE]; pin 3 (E) → F7 [EMIT].
- Leave pin 1 and pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 6. Mount R4 – small upright parts
- Insert R4 (1k, resistor, axial, standing upright) from the top: pin 1 → G6 [EMIT]; pin 2 → G5 [GND].
- Stand it upright with the body over G6; fold the top lead down into G5.
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount C1 – tall parts
- Insert C1 (1uF, electrolytic, radial) from the top: pin 1 (+) → C3 [BASE]; pin 2 (-) → B3 [IN].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount C2 – tall parts
- Insert C2 (10uF, electrolytic, radial) from the top: pin 1 (+) → D9 [COLL]; pin 2 (-) → D10 [OUT].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount C3 – tall parts
- Insert C3 (47uF, electrolytic, radial) from the top: pin 1 (+) → G8 [EMIT]; pin 2 (-) → G9 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~6.3 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount J1 – connectors and controls
- Insert J1 (IN, connector, sip) from the top: pin 1 → D3 [IN]; pin 2 → E3 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 11. Mount J2 – connectors and controls
- Insert J2 (OUT, connector, sip) from the top: pin 1 → C11 [OUT]; pin 2 → D11 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Mount J3 – connectors and controls
- Insert J3 (PWR, connector, sip) from the top: pin 1 → C12 [VCC]; pin 2 → D12 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 13. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 14. Bend legs of R1
- R1 pin 1 (net VCC) at C8: bend the leg flat along C8 → A8 → A10 (4 holes, one 90° corner). Solder it at C8, B8, A8, A9, A10 and cut it just after A10.
- R1 pin 2 (net BASE) at F8: bend the leg flat along F8 → E8 → E7 (2 holes, one 90° corner). Solder it at F8, E8, E7 and cut it just after E7.

## 15. Bend legs of R2
- R2 pin 1 (net BASE) at C4: bend the leg flat along C4 → C3 (1 hole). Solder it at C4, C3 and cut it just after C3.
- R2 pin 2 (net GND) at F4: bend the leg flat along F4 → G4 → G5 (2 holes, one 90° corner). Solder it at F4, G4, G5 and cut it just after G5.

## 16. Bend legs of R3
- R3 pin 1 (net VCC) at B12: bend the leg flat along B12 → A12 → A10 (3 holes, one 90° corner). Solder it at B12, A12, A11, A10 and cut it just after A10.

## 17. Bend legs of Q1
- Q1 pin 1 (net COLL) at D7: bend the leg flat along D7 → D9 (2 holes). Solder it at D7, D8, D9 and cut it just after D9.
- Q1 pin 2 (net BASE) at E7: bend the leg flat along E7 → E5 (2 holes). Solder it at E7, E6, E5 and cut it just after E5.

## 18. Bend legs of R4
- R4 pin 1 (net EMIT) at G6: bend the leg flat along G6 → F6 → F7 (2 holes, one 90° corner). Solder it at G6, F6, F7 and cut it just after F7.
- R4 pin 2 (net GND) at G5: bend the leg flat along G5 → H5 → H8 (4 holes, one 90° corner). Solder it at G5, H5, H6, H7, H8 and cut it just after H8.

## 19. Bend legs of C1
- C1 pin 1 (net BASE) at C3: bend the leg flat along C3 → C5 → D5 (3 holes, one 90° corner). Solder it at C3, C4, C5, D5 and cut it just after D5.
- C1 pin 2 (net IN) at B3: bend the leg flat along B3 → B2 → D2 (3 holes, one 90° corner). Solder it at B3, B2, C2, D2 and cut it just after D2.

## 20. Bend legs of C2
- C2 pin 1 (net COLL) at D9: bend the leg flat along D9 → B9 (2 holes). Solder it at D9, C9, B9 and cut it just after B9.
- C2 pin 2 (net OUT) at D10: bend the leg flat along D10 → C10 → C11 (2 holes, one 90° corner). Solder it at D10, C10, C11 and cut it just after C11.

## 21. Bend legs of C3
- C3 pin 1 (net EMIT) at G8: bend the leg flat along G8 → G7 → F7 (2 holes, one 90° corner). Solder it at G8, G7, F7 and cut it just after F7.
- C3 pin 2 (net GND) at G9: bend the leg flat along G9 → G11 → F11 (3 holes, one 90° corner). Solder it at G9, G10, G11, F11 and cut it just after F11.

## 22. Solder bridges – net VCC
- Make a solder bridge between adjacent pads C12 and B12.

## 23. Solder bridges – net GND
- Make a solder bridge between adjacent pads D12 and D11.
- Make a solder bridge between adjacent pads F11 and E11.
- Make a solder bridge between adjacent pads E11 and D11.
- Make a solder bridge between adjacent pads H8 and H9.
- Make a solder bridge between adjacent pads H9 and G9.
- Make a solder bridge between adjacent pads E3 and F3.
- Make a solder bridge between adjacent pads F3 and F4.

## 24. Solder bridges – net IN
- Make a solder bridge between adjacent pads D3 and D2.

## 25. Solder bridges – net BASE
- Make a solder bridge between adjacent pads E5 and D5.

## 26. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J3.1@C12, R1.1@C8, R3.1@B12
- GND: J3.2@D12, J1.2@E3, J2.2@D11, R2.2@F4, R4.2@G5, C3.2@G9
- IN: J1.1@D3, C1.2@B3
- BASE: C1.1@C3, R1.2@F8, R2.1@C4, Q1.2@E7
- COLL: Q1.1@D7, R3.2@B9, C2.1@D9
- EMIT: Q1.3@F7, R4.1@G6, C3.1@G8
- OUT: C2.2@D10, J2.1@C11
- Then check that neighbouring nets are NOT connected (especially power vs GND).
