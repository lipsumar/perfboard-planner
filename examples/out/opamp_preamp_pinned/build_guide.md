# Build guide: opamp_preamp (U1, J2 pinned)

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 16 × 10 holes (40.6 × 25.4 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Insulated jumper M7–J7
- On the top side, lay an insulated wire from M7 to J7 (net OUT_B, ~13 mm). Solder both ends on the back and trim them flush.

## 3. Insulated jumper K8–G8
- On the top side, lay an insulated wire from K8 to G8 (net VREF, ~15 mm). Solder both ends on the back and trim them flush.

## 4. Mount R1 – flat parts
- Insert R1 (10k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → P5 [VCC]; pin 2 → M5 [VREF].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount R3 – flat parts
- Insert R3 (10k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → C3 [IN_AC]; pin 2 → G3 [INV_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount R4 – flat parts
- Insert R4 (100k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → G2 [INV_A]; pin 2 → D2 [OUT_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 7. Mount R5 – flat parts
- Insert R5 (10k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → E4 [OUT_A]; pin 2 → E8 [FILT].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount R6 – flat parts
- Insert R6 (22k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → J3 [INV_B]; pin 2 → J6 [OUT_B].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount R7 – flat parts
- Insert R7 (10k, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → K1 [INV_B]; pin 2 → K5 [VREF].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (100nF, capacitor, radial) from the top: pin 1 → M2 [VCC]; pin 2 → N2 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 11. Mount C4 – low parts (IC sockets, small caps)
- Insert C4 (10nF, capacitor, radial) from the top: pin 1 → I9 [FILT]; pin 2 → J9 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 12. Mount U1 – low parts (IC sockets, small caps)
- Insert U1 (LM358, ic, dip) from the top: pin 1 → F4 [OUT_A]; pin 2 → F5 [INV_A]; pin 3 → F6 [VREF]; pin 4 → F7 [GND]; pin 5 → I7 [FILT]; pin 6 → I6 [INV_B]; pin 7 → I5 [OUT_B]; pin 8 → I4 [VCC].
- Note: DIP-8 (use a socket); pins can't be bent.
- Solder all pins and trim them.

## 13. Mount R2 – small upright parts
- Insert R2 (10k, resistor, axial, standing upright) from the top: pin 1 → L3 [VREF]; pin 2 → M3 [GND].
- Stand it upright with the body over L3; fold the top lead down into M3.
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 14. Mount C1 – tall parts
- Insert C1 (10uF, electrolytic, radial) from the top: pin 1 (+) → K6 [VREF]; pin 2 (-) → L6 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 15. Mount C3 – tall parts
- Insert C3 (1uF, electrolytic, radial) from the top: pin 1 (+) → B2 [IN_AC]; pin 2 (-) → A2 [IN].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 16. Mount C5 – tall parts
- Insert C5 (10uF, electrolytic, radial) from the top: pin 1 (+) → N7 [OUT_B]; pin 2 (-) → N8 [OUT].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 17. Mount J1 – connectors and controls
- Insert J1 (PWR, connector, sip) from the top: pin 1 → O1 [VCC]; pin 2 → O2 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 18. Mount J2 – connectors and controls
- Insert J2 (IN, connector, sip) from the top: pin 1 → A5 [IN]; pin 2 → A6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 19. Mount J3 – connectors and controls
- Insert J3 (OUT, connector, sip) from the top: pin 1 → P7 [OUT]; pin 2 → P6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 20. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 21. Bend legs of R1
- R1 pin 1 (net VCC) at P5: bend the leg flat along P5 → P1 (4 holes). Solder it at P5, P4, P3, P2, P1 and cut it just after P1.
- R1 pin 2 (net VREF) at M5: bend the leg flat along M5 → K5 (2 holes). Solder it at M5, L5, K5 and cut it just after K5.

## 22. Bend legs of R3
- R3 pin 1 (net IN_AC) at C3: bend the leg flat along C3 → B3 → B2 (2 holes, one 90° corner). Solder it at C3, B3, B2 and cut it just after B2.
- R3 pin 2 (net INV_A) at G3: bend the leg flat along G3 → G5 → F5 (3 holes, one 90° corner). Solder it at G3, G4, G5, F5 and cut it just after F5.

## 23. Bend legs of R4
- R4 pin 1 (net INV_A) at G2: bend the leg flat along G2 → G3 (1 hole). Solder it at G2, G3 and cut it just after G3.

## 24. Bend legs of R5
- R5 pin 1 (net OUT_A) at E4: bend the leg flat along E4 → E2 → D2 (3 holes, one 90° corner). Solder it at E4, E3, E2, D2 and cut it just after D2.
- R5 pin 2 (net FILT) at E8: bend the leg flat along E8 → E9 → H9 (4 holes, one 90° corner). Solder it at E8, E9, F9, G9, H9 and cut it just after H9.

## 25. Bend legs of R6
- R6 pin 1 (net INV_B) at J3: bend the leg flat along J3 → H3 → H5 (4 holes, one 90° corner). Solder it at J3, I3, H3, H4, H5 and cut it just after H5.
- R6 pin 2 (net OUT_B) at J6: bend the leg flat along J6 → J5 → I5 (2 holes, one 90° corner). Solder it at J6, J5, I5 and cut it just after I5.

## 26. Bend legs of R7
- R7 pin 1 (net INV_B) at K1: bend the leg flat along K1 → J1 → J3 (3 holes, one 90° corner). Solder it at K1, J1, J2, J3 and cut it just after J3.
- R7 pin 2 (net VREF) at K5: bend the leg flat along K5 → K6 (1 hole). Solder it at K5, K6 and cut it just after K6.

## 27. Bend legs of C2
- C2 pin 1 (net VCC) at M2: bend the leg flat along M2 → K2 → K3 (3 holes, one 90° corner). Solder it at M2, L2, K2, K3 and cut it just after K3.
- C2 pin 2 (net GND) at N2: bend the leg flat along N2 → N3 (1 hole). Solder it at N2, N3 and cut it just after N3.

## 28. Bend legs of C4
- C4 pin 1 (net FILT) at I9: bend the leg flat along I9 → H9 (1 hole). Solder it at I9, H9 and cut it just after H9.
- C4 pin 2 (net GND) at J9: bend the leg flat along J9 → J10 → H10 (3 holes, one 90° corner). Solder it at J9, J10, I10, H10 and cut it just after H10.

## 29. Bend legs of R2
- R2 pin 1 (net VREF) at L3: bend the leg flat along L3 → L5 (2 holes). Solder it at L3, L4, L5 and cut it just after L5.
- R2 pin 2 (net GND) at M3: bend the leg flat along M3 → N3 → N6 (4 holes, one 90° corner). Solder it at M3, N3, N4, N5, N6 and cut it just after N6.

## 30. Bend legs of C1
- C1 pin 1 (net VREF) at K6: bend the leg flat along K6 → K8 (2 holes). Solder it at K6, K7, K8 and cut it just after K8.
- C1 pin 2 (net GND) at L6: bend the leg flat along L6 → L9 (3 holes). Solder it at L6, L7, L8, L9 and cut it just after L9.

## 31. Bend legs of C3
- C3 pin 2 (net IN) at A2: bend the leg flat along A2 → A4 (2 holes). Solder it at A2, A3, A4 and cut it just after A4.

## 32. Bend legs of C5
- C5 pin 1 (net OUT_B) at N7: bend the leg flat along N7 → M7 (1 hole). Solder it at N7, M7 and cut it just after M7.
- C5 pin 2 (net OUT) at N8: bend the leg flat along N8 → O8 → O7 (2 holes, one 90° corner). Solder it at N8, O8, O7 and cut it just after O7.

## 33. Solder bridges – net VCC
- Make a solder bridge between adjacent pads P1 and O1.

## 34. Solder bridges – net IN
- Make a solder bridge between adjacent pads A5 and A4.

## 35. Solder bridges – net OUT_A
- Make a solder bridge between adjacent pads F4 and E4.

## 36. Solder bridges – net FILT
- Make a solder bridge between adjacent pads I7 and I8.
- Make a solder bridge between adjacent pads I8 and I9.

## 37. Solder bridges – net INV_B
- Make a solder bridge between adjacent pads H5 and H6.
- Make a solder bridge between adjacent pads H6 and I6.

## 38. Solder bridges – net OUT_B
- Make a solder bridge between adjacent pads J7 and J6.

## 39. Solder bridges – net GND
- Make a solder bridge between adjacent pads L9 and K9.
- Make a solder bridge between adjacent pads K9 and J9.
- Make a solder bridge between adjacent pads N6 and M6.
- Make a solder bridge between adjacent pads M6 and L6.
- Make a solder bridge between adjacent pads O2 and N2.
- Make a solder bridge between adjacent pads P6 and O6.
- Make a solder bridge between adjacent pads O6 and N6.

## 40. Solder bridges – net OUT
- Make a solder bridge between adjacent pads P7 and O7.

## 41. Bare wire – net VCC
- Lay tinned bare wire flat on the back along K3 → K4 → I4 (3 holes, 7.6 mm). Solder it to every pad it crosses (K3 → K4 → J4 → I4).

## 42. Bare wire – net VCC
- Lay tinned bare wire flat on the back along O1 → M1 → M2 (3 holes, 7.6 mm). Solder it to every pad it crosses (O1 → N1 → M1 → M2).

## 43. Bare wire – net GND
- Lay tinned bare wire flat on the back along F7 → A7 → A6 (6 holes, 15.2 mm). Solder it to every pad it crosses (F7 → E7 → D7 → C7 → B7 → A7 → A6).

## 44. Bare wire – net GND
- Lay tinned bare wire flat on the back along H10 → D10 → D7 (7 holes, 17.8 mm). Solder it to every pad it crosses (H10 → G10 → F10 → E10 → D10 → D9 → D8 → D7).

## 45. Bare wire – net VREF
- Lay tinned bare wire flat on the back along G8 → G6 → F6 (3 holes, 7.6 mm). Solder it to every pad it crosses (G8 → G7 → G6 → F6).

## 46. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VCC: J1.1@O1, U1.8@I4, R1.1@P5, C2.1@M2
- GND: J1.2@O2, U1.4@F7, R2.2@M3, C1.2@L6, C2.2@N2, C4.2@J9, J2.2@A6, J3.2@P6
- VREF: R1.2@M5, R2.1@L3, C1.1@K6, U1.3@F6, R7.2@K5
- IN: J2.1@A5, C3.2@A2
- IN_AC: C3.1@B2, R3.1@C3
- INV_A: R3.2@G3, R4.1@G2, U1.2@F5
- OUT_A: U1.1@F4, R4.2@D2, R5.1@E4
- FILT: R5.2@E8, C4.1@I9, U1.5@I7
- INV_B: U1.6@I6, R6.1@J3, R7.1@K1
- OUT_B: U1.7@I5, R6.2@J6, C5.1@N7
- OUT: C5.2@N8, J3.1@P7
- Then check that neighbouring nets are NOT connected (especially power vs GND).
