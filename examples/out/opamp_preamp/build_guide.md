# Build guide: opamp_preamp

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 13 × 15 holes (33.0 × 38.1 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount R1 – flat parts
- Insert R1 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → H13 [VCC]; pin 2 → K13 [VREF].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount R2 – flat parts
- Insert R2 (10k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → K12 [VREF]; pin 2 → G12 [GND].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount R3 – flat parts
- Insert R3 (10k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → C4 [IN_AC]; pin 2 → C8 [INV_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 5. Mount R4 – flat parts
- Insert R4 (100k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → B9 [INV_A]; pin 2 → B12 [OUT_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 6. Mount R5 – flat parts
- Insert R5 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → D11 [OUT_A]; pin 2 → D8 [FILT].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount R6 – flat parts
- Insert R6 (22k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → I7 [INV_B]; pin 2 → F7 [OUT_B].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount R7 – flat parts
- Insert R7 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → J8 [INV_B]; pin 2 → J11 [VREF].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (100nF, capacitor, radial) from the top: pin 1 → E13 [VCC]; pin 2 → E12 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount C4 – low parts (IC sockets, small caps)
- Insert C4 (10nF, capacitor, radial) from the top: pin 1 → K9 [FILT]; pin 2 → L9 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 11. Mount U1 – low parts (IC sockets, small caps)
- Insert U1 (LM358, ic, dip) from the top: pin 1 → E11 [OUT_A]; pin 2 → F11 [INV_A]; pin 3 → G11 [VREF]; pin 4 → H11 [GND]; pin 5 → H8 [FILT]; pin 6 → G8 [INV_B]; pin 7 → F8 [OUT_B]; pin 8 → E8 [VCC].
- Note: DIP-8 (use a socket); pins can't be bent.
- Solder all pins and trim them.

## 12. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → K11 [VREF]; pin 2 (-) → L11 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 13. Mount C3 – tall parts
- Insert C3 (1uF, electrolytic, radial) from the top: pin 1 (+) → D3 [IN_AC]; pin 2 (-) → D2 [IN].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 14. Mount C5 – tall parts
- Insert C5 (10uF, electrolytic, radial) from the top: pin 1 (+) → F6 [OUT_B]; pin 2 (-) → F5 [OUT].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 15. Mount J1 – connectors and controls
- Insert J1 (PWR, connector, sip) from the top: pin 1 → I14 [VCC]; pin 2 → J14 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 16. Mount J2 – connectors and controls
- Insert J2 (IN, connector, sip) from the top: pin 1 → J2 [IN]; pin 2 → J3 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 17. Mount J3 – connectors and controls
- Insert J3 (OUT, connector, sip) from the top: pin 1 → I4 [OUT]; pin 2 → J4 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 18. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 19. Bend legs of R1
- R1 pin 1 (net VCC) at H13: bend the leg flat along H13 → E13 (3 holes). Solder it at H13, G13, F13, E13 and cut it just after E13.
- R1 pin 2 (net VREF) at K13: bend the leg flat along K13 → K12 (1 hole). Solder it at K13, K12 and cut it just after K12.

## 20. Bend legs of R2
- R2 pin 1 (net VREF) at K12: bend the leg flat along K12 → K11 (1 hole). Solder it at K12, K11 and cut it just after K11.
- R2 pin 2 (net GND) at G12: bend the leg flat along G12 → J12 → J13 (4 holes, one 90° corner). Solder it at G12, H12, I12, J12, J13 and cut it just after J13.

## 21. Bend legs of R3
- R3 pin 2 (net INV_A) at C8: bend the leg flat along C8 → B8 → B9 (2 holes, one 90° corner). Solder it at C8, B8, B9 and cut it just after B9.

## 22. Bend legs of R4
- R4 pin 1 (net INV_A) at B9: bend the leg flat along B9 → B10 → E10 (4 holes, one 90° corner). Solder it at B9, B10, C10, D10, E10 and cut it just after E10.

## 23. Bend legs of R5
- R5 pin 1 (net OUT_A) at D11: bend the leg flat along D11 → D12 → B12 (3 holes, one 90° corner). Solder it at D11, D12, C12, B12 and cut it just after B12.
- R5 pin 2 (net FILT) at D8: bend the leg flat along D8 → D9 → G9 (4 holes, one 90° corner). Solder it at D8, D9, E9, F9, G9 and cut it just after G9.

## 24. Bend legs of R6
- R6 pin 1 (net INV_B) at I7: bend the leg flat along I7 → G7 → G8 (3 holes, one 90° corner). Solder it at I7, H7, G7, G8 and cut it just after G8.
- R6 pin 2 (net OUT_B) at F7: bend the leg flat along F7 → F6 (1 hole). Solder it at F7, F6 and cut it just after F6.

## 25. Bend legs of R7
- R7 pin 1 (net INV_B) at J8: bend the leg flat along J8 → J7 → I7 (2 holes, one 90° corner). Solder it at J8, J7, I7 and cut it just after I7.
- R7 pin 2 (net VREF) at J11: bend the leg flat along J11 → J10 → G10 (4 holes, one 90° corner). Solder it at J11, J10, I10, H10, G10 and cut it just after G10.

## 26. Bend legs of C2
- C2 pin 1 (net VCC) at E13: bend the leg flat along E13 → B13 (3 holes). Solder it at E13, D13, C13, B13 and cut it just after B13.
- C2 pin 2 (net GND) at E12: bend the leg flat along E12 → G12 (2 holes). Solder it at E12, F12, G12 and cut it just after G12.

## 27. Bend legs of C4
- C4 pin 1 (net FILT) at K9: bend the leg flat along K9 → H9 (3 holes). Solder it at K9, J9, I9, H9 and cut it just after H9.
- C4 pin 2 (net GND) at L9: bend the leg flat along L9 → L11 (2 holes). Solder it at L9, L10, L11 and cut it just after L11.

## 28. Bend legs of C1
- C1 pin 1 (net VREF) at K11: bend the leg flat along K11 → J11 (1 hole). Solder it at K11, J11 and cut it just after J11.
- C1 pin 2 (net GND) at L11: bend the leg flat along L11 → L14 (3 holes). Solder it at L11, L12, L13, L14 and cut it just after L14.

## 29. Bend legs of C3
- C3 pin 1 (net IN_AC) at D3: bend the leg flat along D3 → C3 → C4 (2 holes, one 90° corner). Solder it at D3, C3, C4 and cut it just after C4.
- C3 pin 2 (net IN) at D2: bend the leg flat along D2 → G2 (3 holes). Solder it at D2, E2, F2, G2 and cut it just after G2.

## 30. Bend legs of C5
- C5 pin 2 (net OUT) at F5: bend the leg flat along F5 → H5 → H4 (3 holes, one 90° corner). Solder it at F5, G5, H5, H4 and cut it just after H4.

## 31. Solder bridges – net GND
- Make a solder bridge between adjacent pads K15 and L15.
- Make a solder bridge between adjacent pads J15 and K15.
- Make a solder bridge between adjacent pads J14 and J15.
- Make a solder bridge between adjacent pads J13 and J14.
- Make a solder bridge between adjacent pads H11 and H12.
- Make a solder bridge between adjacent pads L14 and L15.
- Make a solder bridge between adjacent pads J3 and J4.

## 32. Solder bridges – net VCC
- Make a solder bridge between adjacent pads I14 and H14.
- Make a solder bridge between adjacent pads H14 and H13.

## 33. Solder bridges – net VREF
- Make a solder bridge between adjacent pads G10 and G11.

## 34. Solder bridges – net INV_A
- Make a solder bridge between adjacent pads F11 and F10.
- Make a solder bridge between adjacent pads F10 and E10.

## 35. Solder bridges – net OUT_A
- Make a solder bridge between adjacent pads E11 and D11.

## 36. Solder bridges – net FILT
- Make a solder bridge between adjacent pads H8 and H9.
- Make a solder bridge between adjacent pads H9 and G9.

## 37. Solder bridges – net OUT_B
- Make a solder bridge between adjacent pads F8 and F7.

## 38. Solder bridges – net OUT
- Make a solder bridge between adjacent pads I4 and H4.

## 39. Bare wire – net GND
- Lay tinned bare wire flat on the back along J4 → L4 → L9 (7 holes, 17.8 mm). Solder it to every pad it crosses (J4 → K4 → L4 → L5 → L6 → L7 → L8 → L9).

## 40. Bare wire – net VCC
- Lay tinned bare wire flat on the back along B13 → A13 → A7 → E7 → E8 (12 holes, 30.5 mm). Solder it to every pad it crosses (B13 → A13 → A12 → A11 → A10 → A9 → A8 → A7 → B7 → C7 → D7 → E7 → E8).

## 41. Bare wire – net IN
- Lay tinned bare wire flat on the back along J2 → G2 (3 holes, 7.6 mm). Solder it to every pad it crosses (J2 → I2 → H2 → G2).

## 42. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@I14, U1.8@E8, R1.1@H13, C2.1@E13
- GND: J1.2@J14, U1.4@H11, R2.2@G12, C1.2@L11, C2.2@E12, C4.2@L9, J2.2@J3, J3.2@J4
- VREF: R1.2@K13, R2.1@K12, C1.1@K11, U1.3@G11, R7.2@J11
- IN: J2.1@J2, C3.2@D2
- IN_AC: C3.1@D3, R3.1@C4
- INV_A: R3.2@C8, R4.1@B9, U1.2@F11
- OUT_A: U1.1@E11, R4.2@B12, R5.1@D11
- FILT: R5.2@D8, C4.1@K9, U1.5@H8
- INV_B: U1.6@G8, R6.1@I7, R7.1@J8
- OUT_B: U1.7@F8, R6.2@F7, C5.1@F6
- OUT: C5.2@F5, J3.1@I4
- Then check that neighbouring nets are NOT connected (especially power vs GND).
