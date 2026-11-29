# Build guide: lm317_psu

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 15 × 12 holes (38.1 × 30.5 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount D1 – flat parts
- Insert D1 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → B9 [VRAW]; pin 2 (A) → B6 [AC1].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount D2 – flat parts
- Insert D2 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → C8 [VRAW]; pin 2 (A) → C5 [AC2].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 4. Mount D3 – flat parts
- Insert D3 (1N4007, diode, axial, flat, leads bent at 10.16 mm) from the top: pin 1 (K) → D3 [AC1]; pin 2 (A) → H3 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount D4 – flat parts
- Insert D4 (1N4007, diode, axial, flat, leads bent at 10.16 mm) from the top: pin 1 (K) → D6 [AC2]; pin 2 (A) → H6 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount D5 – flat parts
- Insert D5 (1N4007, diode, axial, flat, leads bent at 10.16 mm) from the top: pin 1 (K) → L9 [VRAW]; pin 2 (A) → L5 [VOUT].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount R1 – flat parts
- Insert R1 (240, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → I3 [VOUT]; pin 2 → L3 [ADJ].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount R3 – flat parts
- Insert R3 (2k2, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → K7 [VOUT]; pin 2 → G7 [LED_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 9. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (100nF, capacitor, radial) from the top: pin 1 → K9 [VRAW]; pin 2 → J9 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount C5 – low parts (IC sockets, small caps)
- Insert C5 (100nF, capacitor, radial) from the top: pin 1 → K5 [VOUT]; pin 2 → K4 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 11. Mount D6 – small upright parts
- Insert D6 (LED green, led, radial) from the top: pin 1 (K) → H9 [GND]; pin 2 (A) → H8 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 12. Mount R2 – small upright parts
- Insert R2 (1k5, resistor, axial, standing upright) from the top: pin 1 → L2 [ADJ]; pin 2 → K2 [GND].
- Stand it upright with the body over L2; fold the top lead down into K2.
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 13. Mount C1 – tall parts
- Insert C1 (1000uF, electrolytic, radial) from the top: pin 1 (+) → D9 [VRAW]; pin 2 (-) → F9 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~10.0 mm body; pin 1 = +.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 14. Mount C3 – tall parts
- Insert C3 (10uF, electrolytic, radial) from the top: pin 1 (+) → M4 [ADJ]; pin 2 (-) → M3 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 15. Mount C4 – tall parts
- Insert C4 (10uF, electrolytic, radial) from the top: pin 1 (+) → H4 [VOUT]; pin 2 (-) → H5 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 16. Mount U1 – tall parts
- Insert U1 (LM317_TO-220, regulator, to220) from the top: pin 1 (ADJ) → M6 [ADJ]; pin 2 (OUT) → M7 [VOUT]; pin 3 (IN) → M8 [VRAW].
- Note: TO-220 standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 17. Mount J1 – connectors and controls
- Insert J1 (AC 12V, connector, sip) from the top: pin 1 → D4 [AC1]; pin 2 → D5 [AC2].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 18. Mount J2 – connectors and controls
- Insert J2 (OUT, connector, sip) from the top: pin 1 → J6 [VOUT]; pin 2 → I6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 19. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 20. Bend legs of D1
- D1 pin 1 (net VRAW) at B9: bend the leg flat along B9 → B10 → E10 (4 holes, one 90° corner). Solder it at B9, B10, C10, D10, E10 and cut it just after E10.
- D1 pin 2 (net AC1) at B6: bend the leg flat along B6 → B4 → C4 (3 holes, one 90° corner). Solder it at B6, B5, B4, C4 and cut it just after C4.

## 21. Bend legs of D2
- D2 pin 1 (net VRAW) at C8: bend the leg flat along C8 → B8 → B9 (2 holes, one 90° corner). Solder it at C8, B8, B9 and cut it just after B9.

## 22. Bend legs of D3
- D3 pin 1 (net AC1) at D3: bend the leg flat along D3 → D4 (1 hole). Solder it at D3, D4 and cut it just after D4.
- D3 pin 2 (net GND) at H3: bend the leg flat along H3 → G3 → G5 (3 holes, one 90° corner). Solder it at H3, G3, G4, G5 and cut it just after G5.

## 23. Bend legs of D4
- D4 pin 1 (net AC2) at D6: bend the leg flat along D6 → D5 (1 hole). Solder it at D6, D5 and cut it just after D5.
- D4 pin 2 (net GND) at H6: bend the leg flat along H6 → I6 → I9 (4 holes, one 90° corner). Solder it at H6, I6, I7, I8, I9 and cut it just after I9.

## 24. Bend legs of D5
- D5 pin 1 (net VRAW) at L9: bend the leg flat along L9 → K9 (1 hole). Solder it at L9, K9 and cut it just after K9.
- D5 pin 2 (net VOUT) at L5: bend the leg flat along L5 → K5 → K7 (3 holes, one 90° corner). Solder it at L5, K5, K6, K7 and cut it just after K7.

## 25. Bend legs of R1
- R1 pin 1 (net VOUT) at I3: bend the leg flat along I3 → J3 → J6 (4 holes, one 90° corner). Solder it at I3, J3, J4, J5, J6 and cut it just after J6.
- R1 pin 2 (net ADJ) at L3: bend the leg flat along L3 → L2 (1 hole). Solder it at L3, L2 and cut it just after L2.

## 26. Bend legs of R3
- R3 pin 1 (net VOUT) at K7: bend the leg flat along K7 → M7 (2 holes). Solder it at K7, L7, M7 and cut it just after M7.

## 27. Bend legs of C2
- C2 pin 1 (net VRAW) at K9: bend the leg flat along K9 → K10 → I10 (3 holes, one 90° corner). Solder it at K9, K10, J10, I10 and cut it just after I10.
- C2 pin 2 (net GND) at J9: bend the leg flat along J9 → H9 (2 holes). Solder it at J9, I9, H9 and cut it just after H9.

## 28. Bend legs of C5
- C5 pin 2 (net GND) at K4: bend the leg flat along K4 → K2 (2 holes). Solder it at K4, K3, K2 and cut it just after K2.

## 29. Bend legs of D6
- D6 pin 1 (net GND) at H9: bend the leg flat along H9 → F9 (2 holes). Solder it at H9, G9, F9 and cut it just after F9.
- D6 pin 2 (net LED_A) at H8: bend the leg flat along H8 → G8 → G7 (2 holes, one 90° corner). Solder it at H8, G8, G7 and cut it just after G7.

## 30. Bend legs of R2
- R2 pin 2 (net GND) at K2: bend the leg flat along K2 → H2 → H3 (4 holes, one 90° corner). Solder it at K2, J2, I2, H2, H3 and cut it just after H3.

## 31. Bend legs of C1
- C1 pin 1 (net VRAW) at D9: bend the leg flat along D9 → B9 (2 holes). Solder it at D9, C9, B9 and cut it just after B9.

## 32. Bend legs of C3
- C3 pin 1 (net ADJ) at M4: bend the leg flat along M4 → L4 → L3 (2 holes, one 90° corner). Solder it at M4, L4, L3 and cut it just after L3.
- C3 pin 2 (net GND) at M3: bend the leg flat along M3 → M1 → L1 (3 holes, one 90° corner). Solder it at M3, M2, M1, L1 and cut it just after L1.

## 33. Bend legs of C4
- C4 pin 1 (net VOUT) at H4: bend the leg flat along H4 → J4 (2 holes). Solder it at H4, I4, J4 and cut it just after J4.
- C4 pin 2 (net GND) at H5: bend the leg flat along H5 → H6 (1 hole). Solder it at H5, H6 and cut it just after H6.

## 34. Bend legs of U1
- U1 pin 1 (net ADJ) at M6: bend the leg flat along M6 → M5 (1 hole). Solder it at M6, M5 and cut it just after M5.
- U1 pin 2 (net VOUT) at M7: bend the leg flat along M7 → N7 (1 hole). Solder it at M7, N7 and cut it just after N7.
- U1 pin 3 (net VRAW) at M8: bend the leg flat along M8 → L8 (1 hole). Solder it at M8, L8 and cut it just after L8.

## 35. Solder bridges – net VOUT
- Make a solder bridge between adjacent pads N7 and O7.
- Make a solder bridge between adjacent pads J6 and K6.

## 36. Solder bridges – net AC1
- Make a solder bridge between adjacent pads D4 and C4.

## 37. Solder bridges – net AC2
- Make a solder bridge between adjacent pads D5 and C5.

## 38. Solder bridges – net VRAW
- Make a solder bridge between adjacent pads L8 and L9.

## 39. Solder bridges – net GND
- Make a solder bridge between adjacent pads G5 and H5.
- Make a solder bridge between adjacent pads L1 and K1.
- Make a solder bridge between adjacent pads K1 and K2.

## 40. Solder bridges – net ADJ
- Make a solder bridge between adjacent pads M5 and M4.

## 41. Bare wire – net VRAW
- Lay tinned bare wire flat on the back along I10 → E10 (4 holes, 10.2 mm). Solder it to every pad it crosses (I10 → H10 → G10 → F10 → E10).

## 42. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- AC1: J1.1@D4, D1.2@B6, D3.1@D3
- AC2: J1.2@D5, D2.2@C5, D4.1@D6
- VRAW: D1.1@B9, D2.1@C8, C1.1@D9, C2.1@K9, U1.3@M8, D5.1@L9
- GND: D3.2@H3, D4.2@H6, C1.2@F9, C2.2@J9, R2.2@K2, C3.2@M3, C4.2@H5, C5.2@K4, D6.1@H9, J2.2@I6
- ADJ: U1.1@M6, R1.2@L3, R2.1@L2, C3.1@M4
- VOUT: U1.2@M7, R1.1@I3, D5.2@L5, C4.1@H4, C5.1@K5, R3.1@K7, J2.1@J6
- LED_A: R3.2@G7, D6.2@H8
- Then check that neighbouring nets are NOT connected (especially power vs GND).
