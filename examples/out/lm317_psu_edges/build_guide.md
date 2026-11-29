# Build guide: lm317_psu (J1 left, J2 right)

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 14 × 11 holes (35.6 × 27.9 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount D1 – flat parts
- Insert D1 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → E3 [VRAW]; pin 2 (A) → B3 [AC1].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount D2 – flat parts
- Insert D2 (1N4007, diode, axial, flat, leads bent at 10.16 mm) from the top: pin 1 (K) → B9 [VRAW]; pin 2 (A) → B5 [AC2].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount D3 – flat parts
- Insert D3 (1N4007, diode, axial, flat, leads bent at 10.16 mm) from the top: pin 1 (K) → B4 [AC1]; pin 2 (A) → F4 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount D4 – flat parts
- Insert D4 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → D5 [AC2]; pin 2 (A) → G5 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount D5 – flat parts
- Insert D5 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → K2 [VRAW]; pin 2 (A) → K5 [VOUT].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount R1 – flat parts
- Insert R1 (240, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → M10 [VOUT]; pin 2 → I10 [ADJ].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount R2 – flat parts
- Insert R2 (1k5, resistor, axial, flat, leads bent at 10.16 mm) from the top: pin 1 → J6 [ADJ]; pin 2 → N6 [GND].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount R3 – flat parts
- Insert R3 (2k2, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → L9 [VOUT]; pin 2 → I9 [LED_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (100nF, capacitor, radial) from the top: pin 1 → H5 [VRAW]; pin 2 → H6 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 11. Mount C5 – low parts (IC sockets, small caps)
- Insert C5 (100nF, capacitor, radial) from the top: pin 1 → L2 [VOUT]; pin 2 → M2 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 12. Mount D6 – small upright parts
- Insert D6 (LED green, led, radial) from the top: pin 1 (K) → H11 [GND]; pin 2 (A) → H10 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Solder all pins and trim them.

## 13. Mount C1 – tall parts
- Insert C1 (1000uF, electrolytic, radial) from the top: pin 1 (+) → E8 [VRAW]; pin 2 (-) → G8 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~10.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 14. Mount C3 – tall parts
- Insert C3 (10uF, electrolytic, radial) from the top: pin 1 (+) → J7 [ADJ]; pin 2 (-) → I7 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 15. Mount C4 – tall parts
- Insert C4 (10uF, electrolytic, radial) from the top: pin 1 (+) → M8 [VOUT]; pin 2 (-) → N8 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 16. Mount U1 – tall parts
- Insert U1 (LM317_TO-220, regulator, to220) from the top: pin 1 (ADJ) → J5 [ADJ]; pin 2 (OUT) → J4 [VOUT]; pin 3 (IN) → J3 [VRAW].
- Note: TO-220 standing upright.
- Leave pin 1 and pin 3 long (bent on the back later). Solder the other pin(s) now and trim them.

## 17. Mount J1 – connectors and controls
- Insert J1 (AC 12V, connector, sip) from the top: pin 1 → A3 [AC1]; pin 2 → A4 [AC2].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 18. Mount J2 – connectors and controls
- Insert J2 (OUT, connector, sip) from the top: pin 1 → M5 [VOUT]; pin 2 → N5 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 19. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 20. Bend legs of D1
- D1 pin 1 (net VRAW) at E3: bend the leg flat along E3 → E7 (4 holes). Solder it at E3, E4, E5, E6, E7 and cut it just after E7.
- D1 pin 2 (net AC1) at B3: bend the leg flat along B3 → A3 (1 hole). Solder it at B3, A3 and cut it just after A3.

## 21. Bend legs of D2
- D2 pin 1 (net VRAW) at B9: bend the leg flat along B9 → D9 → D8 (3 holes, one 90° corner). Solder it at B9, C9, D9, D8 and cut it just after D8.
- D2 pin 2 (net AC2) at B5: bend the leg flat along B5 → A5 → A4 (2 holes, one 90° corner). Solder it at B5, A5, A4 and cut it just after A4.

## 22. Bend legs of D3
- D3 pin 1 (net AC1) at B4: bend the leg flat along B4 → B3 (1 hole). Solder it at B4, B3 and cut it just after B3.
- D3 pin 2 (net GND) at F4: bend the leg flat along F4 → G4 → G5 (2 holes, one 90° corner). Solder it at F4, G4, G5 and cut it just after G5.

## 23. Bend legs of D4
- D4 pin 1 (net AC2) at D5: bend the leg flat along D5 → B5 (2 holes). Solder it at D5, C5, B5 and cut it just after B5.
- D4 pin 2 (net GND) at G5: bend the leg flat along G5 → G8 (3 holes). Solder it at G5, G6, G7, G8 and cut it just after G8.

## 24. Bend legs of D5
- D5 pin 1 (net VRAW) at K2: bend the leg flat along K2 → J2 → J3 (2 holes, one 90° corner). Solder it at K2, J2, J3 and cut it just after J3.
- D5 pin 2 (net VOUT) at K5: bend the leg flat along K5 → K4 → J4 (2 holes, one 90° corner). Solder it at K5, K4, J4 and cut it just after J4.

## 25. Bend legs of R1
- R1 pin 1 (net VOUT) at M10: bend the leg flat along M10 → M8 (2 holes). Solder it at M10, M9, M8 and cut it just after M8.
- R1 pin 2 (net ADJ) at I10: bend the leg flat along I10 → J10 → J8 (3 holes, one 90° corner). Solder it at I10, J10, J9, J8 and cut it just after J8.

## 26. Bend legs of R2
- R2 pin 1 (net ADJ) at J6: bend the leg flat along J6 → J7 (1 hole). Solder it at J6, J7 and cut it just after J7.
- R2 pin 2 (net GND) at N6: bend the leg flat along N6 → N8 (2 holes). Solder it at N6, N7, N8 and cut it just after N8.

## 27. Bend legs of R3
- R3 pin 1 (net VOUT) at L9: bend the leg flat along L9 → M9 (1 hole). Solder it at L9, M9 and cut it just after M9.
- R3 pin 2 (net LED_A) at I9: bend the leg flat along I9 → H9 → H10 (2 holes, one 90° corner). Solder it at I9, H9, H10 and cut it just after H10.

## 28. Bend legs of C2
- C2 pin 1 (net VRAW) at H5: bend the leg flat along H5 → H3 → G3 (3 holes, one 90° corner). Solder it at H5, H4, H3, G3 and cut it just after G3.
- C2 pin 2 (net GND) at H6: bend the leg flat along H6 → G6 (1 hole). Solder it at H6, G6 and cut it just after G6.

## 29. Bend legs of C5
- C5 pin 1 (net VOUT) at L2: bend the leg flat along L2 → L4 → K4 (3 holes, one 90° corner). Solder it at L2, L3, L4, K4 and cut it just after K4.
- C5 pin 2 (net GND) at M2: bend the leg flat along M2 → N2 → N4 (3 holes, one 90° corner). Solder it at M2, N2, N3, N4 and cut it just after N4.

## 30. Bend legs of C1
- C1 pin 1 (net VRAW) at E8: bend the leg flat along E8 → D8 (1 hole). Solder it at E8, D8 and cut it just after D8.
- C1 pin 2 (net GND) at G8: bend the leg flat along G8 → G11 (3 holes). Solder it at G8, G9, G10, G11 and cut it just after G11.

## 31. Bend legs of C3
- C3 pin 1 (net ADJ) at J7: bend the leg flat along J7 → J8 (1 hole). Solder it at J7, J8 and cut it just after J8.
- C3 pin 2 (net GND) at I7: bend the leg flat along I7 → G7 (2 holes). Solder it at I7, H7, G7 and cut it just after G7.

## 32. Bend legs of C4
- C4 pin 1 (net VOUT) at M8: bend the leg flat along M8 → M5 (3 holes). Solder it at M8, M7, M6, M5 and cut it just after M5.
- C4 pin 2 (net GND) at N8: bend the leg flat along N8 → N11 (3 holes). Solder it at N8, N9, N10, N11 and cut it just after N11.

## 33. Bend legs of U1
- U1 pin 1 (net ADJ) at J5: bend the leg flat along J5 → J6 (1 hole). Solder it at J5, J6 and cut it just after J6.
- U1 pin 3 (net VRAW) at J3: bend the leg flat along J3 → I3 (1 hole). Solder it at J3, I3 and cut it just after I3.

## 34. Solder bridges – net GND
- Make a solder bridge between adjacent pads N5 and N6.
- Make a solder bridge between adjacent pads N4 and N5.

## 35. Solder bridges – net VRAW
- Make a solder bridge between adjacent pads E7 and E8.
- Make a solder bridge between adjacent pads G3 and F3.
- Make a solder bridge between adjacent pads F3 and E3.
- Make a solder bridge between adjacent pads I3 and H3.

## 36. Solder bridges – net VOUT
- Make a solder bridge between adjacent pads M5 and L5.
- Make a solder bridge between adjacent pads L5 and K5.

## 37. Bare wire – net GND
- Lay tinned bare wire flat on the back along G11 → N11 (7 holes, 17.8 mm). Solder it to every pad it crosses (G11 → H11 → I11 → J11 → K11 → L11 → M11 → N11).

## 38. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- AC1: J1.1@A3, D1.2@B3, D3.1@B4
- AC2: J1.2@A4, D2.2@B5, D4.1@D5
- VRAW: D1.1@E3, D2.1@B9, C1.1@E8, C2.1@H5, U1.3@J3, D5.1@K2
- GND: D3.2@F4, D4.2@G5, C1.2@G8, C2.2@H6, R2.2@N6, C3.2@I7, C4.2@N8, C5.2@M2, D6.1@H11, J2.2@N5
- ADJ: U1.1@J5, R1.2@I10, R2.1@J6, C3.1@J7
- VOUT: U1.2@J4, R1.1@M10, D5.2@K5, C4.1@M8, C5.1@L2, R3.1@L9, J2.1@M5
- LED_A: R3.2@I9, D6.2@H10
- Then check that neighbouring nets are NOT connected (especially power vs GND).
