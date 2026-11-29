# Build guide: regulator_7805

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 10 × 10 holes (25.4 × 25.4 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount D1 – flat parts
- Insert D1 (1N4007, diode, axial) from the top: pin 1 (K) → H2 [VRAW]; pin 2 (A) → H6 [VIN].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe).
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 3. Mount R1 – flat parts
- Insert R1 (1k, resistor, axial) from the top: pin 1 → D9 [5V]; pin 2 → H9 [LED_A].
- Note: 1/4 W axial, lying flat, 10.16 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (330nF, capacitor, radial) from the top: pin 1 → F3 [VRAW]; pin 2 → E3 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount C3 – low parts (IC sockets, small caps)
- Insert C3 (100nF, capacitor, radial) from the top: pin 1 → F8 [5V]; pin 2 → F7 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount D2 – small upright parts
- Insert D2 (LED green, led, radial) from the top: pin 1 (K) → H8 [GND]; pin 2 (A) → H7 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 7. Mount C1 – tall parts
- Insert C1 (100uF, electrolytic, radial) from the top: pin 1 (+) → C3 [VRAW]; pin 2 (-) → D3 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~6.3 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount C4 – tall parts
- Insert C4 (10uF, electrolytic, radial) from the top: pin 1 (+) → D8 [5V]; pin 2 (-) → D7 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave pin 2 long (bent on the back later). Solder the other pin(s) now and trim them.

## 9. Mount U1 – tall parts
- Insert U1 (L7805, regulator, to220) from the top: pin 1 (IN) → C5 [VRAW]; pin 2 (GND) → D5 [GND]; pin 3 (OUT) → E5 [5V].
- Note: TO-220 standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount J1 – connectors and controls
- Insert J1 (IN 9-12V, connector, sip) from the top: pin 1 → G6 [VIN]; pin 2 → F6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 11. Mount J2 – connectors and controls
- Insert J2 (OUT 5V, connector, sip) from the top: pin 1 → E6 [5V]; pin 2 → D6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 13. Bend legs of D1
- D1 pin 1 (net VRAW) at H2: bend the leg flat along H2 → F2 (2 holes). Solder it at H2, G2, F2 and cut it just after F2.
- D1 pin 2 (net VIN) at H6: bend the leg flat along H6 → G6 (1 hole). Solder it at H6, G6 and cut it just after G6.

## 14. Bend legs of R1
- R1 pin 1 (net 5V) at D9: bend the leg flat along D9 → D8 (1 hole). Solder it at D9, D8 and cut it just after D8.
- R1 pin 2 (net LED_A) at H9: bend the leg flat along H9 → J9 → J7 (4 holes, one 90° corner). Solder it at H9, I9, J9, J8, J7 and cut it just after J7.

## 15. Bend legs of C2
- C2 pin 1 (net VRAW) at F3: bend the leg flat along F3 → F2 → D2 (3 holes, one 90° corner). Solder it at F3, F2, E2, D2 and cut it just after D2.
- C2 pin 2 (net GND) at E3: bend the leg flat along E3 → D3 (1 hole). Solder it at E3, D3 and cut it just after D3.

## 16. Bend legs of C3
- C3 pin 1 (net 5V) at F8: bend the leg flat along F8 → D8 (2 holes). Solder it at F8, E8, D8 and cut it just after D8.
- C3 pin 2 (net GND) at F7: bend the leg flat along F7 → F6 (1 hole). Solder it at F7, F6 and cut it just after F6.

## 17. Bend legs of D2
- D2 pin 1 (net GND) at H8: bend the leg flat along H8 → G8 → G7 (2 holes, one 90° corner). Solder it at H8, G8, G7 and cut it just after G7.
- D2 pin 2 (net LED_A) at H7: bend the leg flat along H7 → J7 (2 holes). Solder it at H7, I7, J7 and cut it just after J7.

## 18. Bend legs of C1
- C1 pin 1 (net VRAW) at C3: bend the leg flat along C3 → C4 (1 hole). Solder it at C3, C4 and cut it just after C4.
- C1 pin 2 (net GND) at D3: bend the leg flat along D3 → D4 (1 hole). Solder it at D3, D4 and cut it just after D4.

## 19. Bend legs of C4
- C4 pin 2 (net GND) at D7: bend the leg flat along D7 → D6 (1 hole). Solder it at D7, D6 and cut it just after D6.

## 20. Bend legs of U1
- U1 pin 1 (net VRAW) at C5: bend the leg flat along C5 → C4 (1 hole). Solder it at C5, C4 and cut it just after C4.
- U1 pin 2 (net GND) at D5: bend the leg flat along D5 → D4 (1 hole). Solder it at D5, D4 and cut it just after D4.
- U1 pin 3 (net 5V) at E5: bend the leg flat along E5 → E6 (1 hole). Solder it at E5, E6 and cut it just after E6.

## 21. Solder bridges – net 5V
- Make a solder bridge between adjacent pads E6 and E7.
- Make a solder bridge between adjacent pads E7 and E8.

## 22. Solder bridges – net VRAW
- Make a solder bridge between adjacent pads D2 and C2.
- Make a solder bridge between adjacent pads C2 and C3.

## 23. Solder bridges – net GND
- Make a solder bridge between adjacent pads D6 and D5.
- Make a solder bridge between adjacent pads G7 and F7.

## 24. Bare wire – net GND
- Lay tinned bare wire flat on the back along F6 → F4 → D4 (4 holes, 10.2 mm). Solder it to every pad it crosses (F6 → F5 → F4 → E4 → D4).

## 25. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VIN: J1.1@G6, D1.2@H6
- VRAW: D1.1@H2, C1.1@C3, C2.1@F3, U1.1@C5
- GND: J1.2@F6, C1.2@D3, C2.2@E3, U1.2@D5, C3.2@F7, C4.2@D7, D2.1@H8, J2.2@D6
- 5V: U1.3@E5, C3.1@F8, C4.1@D8, R1.1@D9, J2.1@E6
- LED_A: R1.2@H9, D2.2@H7
- Then check that neighbouring nets are NOT connected (especially power vs GND).
