# Build guide: regulator_7805

## 1. Prepare the board
- Cut a piece of bare perfboard of at least 12 × 9 holes (30.5 × 22.9 mm).
- Hole names: columns A, B, C… from left to right and rows 1, 2, 3… from top to bottom, as seen from the component (top) side. Mark A1 on both sides of the board.
- Bottom-side views are mirrored left/right: that's what you see after flipping the board over its vertical axis.

## 2. Mount D1 – flat parts
- Insert D1 (1N4007, diode, axial, flat, leads bent at 7.62 mm) from the top: pin 1 (K) → B3 [VRAW]; pin 2 (A) → B6 [VIN].
- Polarized: double-check the orientation (pin labels above).
- Note: axial diode; pin 1 = cathode (stripe); flat or standing upright.
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 3. Mount R1 – flat parts
- Insert R1 (1k, resistor, axial, flat, leads bent at 7.62 mm) from the top: pin 1 → J7 [5V]; pin 2 → G7 [LED_A].
- Note: 1/4 W axial: flat at 10.16 mm, or 7.62 mm, or standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 4. Mount C2 – low parts (IC sockets, small caps)
- Insert C2 (330nF, capacitor, radial) from the top: pin 1 → D3 [VRAW]; pin 2 → D4 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 5. Mount C3 – low parts (IC sockets, small caps)
- Insert C3 (100nF, capacitor, radial) from the top: pin 1 → H6 [5V]; pin 2 → H5 [GND].
- Note: ceramic/film radial, 2.54 mm.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 6. Mount D2 – small upright parts
- Insert D2 (LED green, led, radial) from the top: pin 1 (K) → E7 [GND]; pin 2 (A) → F7 [LED_A].
- Polarized: double-check the orientation (pin labels above).
- Note: 5 mm LED; KiCad LED pin 1 = cathode (short leg, flat side).
- Leave pin 1 long (bent on the back later). Solder the other pin(s) now and trim them.

## 7. Mount C1 – tall parts
- Insert C1 (100uF, electrolytic, radial) from the top: pin 1 (+) → H3 [VRAW]; pin 2 (-) → H4 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~6.3 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 8. Mount C4 – tall parts
- Insert C4 (10uF, electrolytic, radial) from the top: pin 1 (+) → J6 [5V]; pin 2 (-) → J5 [GND].
- Polarized: double-check the orientation (pin labels above).
- Note: radial electrolytic, ~5.0 mm body; pin 1 = +.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 9. Mount U1 – tall parts
- Insert U1 (L7805, regulator, to220) from the top: pin 1 (IN) → F3 [VRAW]; pin 2 (GND) → F4 [GND]; pin 3 (OUT) → F5 [5V].
- Note: TO-220 standing upright.
- Leave all legs long: they get bent on the back later (step 'Bend legs'). Bend them slightly outward to hold the part.

## 10. Mount J1 – connectors and controls
- Insert J1 (IN 9-12V, connector, sip) from the top: pin 1 → C6 [VIN]; pin 2 → D6 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 11. Mount J2 – connectors and controls
- Insert J2 (OUT 5V, connector, sip) from the top: pin 1 → E5 [5V]; pin 2 → D5 [GND].
- Note: pin header, 2.54 mm.
- Solder all pins and trim them.

## 12. Flip the board
- Turn the board over its vertical (left/right) axis. All the next steps follow the mirrored bottom view: column letters now run right to left.

## 13. Bend legs of D1
- D1 pin 1 (net VRAW) at B3: bend the leg flat along B3 → E3 (3 holes). Solder it at B3, C3, D3, E3 and cut it just after E3.

## 14. Bend legs of R1
- R1 pin 1 (net 5V) at J7: bend the leg flat along J7 → J6 (1 hole). Solder it at J7, J6 and cut it just after J6.
- R1 pin 2 (net LED_A) at G7: bend the leg flat along G7 → F7 (1 hole). Solder it at G7, F7 and cut it just after F7.

## 15. Bend legs of C2
- C2 pin 1 (net VRAW) at D3: bend the leg flat along D3 → B3 (2 holes). Solder it at D3, C3, B3 and cut it just after B3.
- C2 pin 2 (net GND) at D4: bend the leg flat along D4 → G4 (3 holes). Solder it at D4, E4, F4, G4 and cut it just after G4.

## 16. Bend legs of C3
- C3 pin 1 (net 5V) at H6: bend the leg flat along H6 → F6 → F5 (3 holes, one 90° corner). Solder it at H6, G6, F6, F5 and cut it just after F5.
- C3 pin 2 (net GND) at H5: bend the leg flat along H5 → H4 (1 hole). Solder it at H5, H4 and cut it just after H4.

## 17. Bend legs of D2
- D2 pin 1 (net GND) at E7: bend the leg flat along E7 → D7 → D6 (2 holes, one 90° corner). Solder it at E7, D7, D6 and cut it just after D6.

## 18. Bend legs of C1
- C1 pin 1 (net VRAW) at H3: bend the leg flat along H3 → F3 (2 holes). Solder it at H3, G3, F3 and cut it just after F3.
- C1 pin 2 (net GND) at H4: bend the leg flat along H4 → G4 (1 hole). Solder it at H4, G4 and cut it just after G4.

## 19. Bend legs of C4
- C4 pin 1 (net 5V) at J6: bend the leg flat along J6 → H6 (2 holes). Solder it at J6, I6, H6 and cut it just after H6.
- C4 pin 2 (net GND) at J5: bend the leg flat along J5 → H5 (2 holes). Solder it at J5, I5, H5 and cut it just after H5.

## 20. Bend legs of U1
- U1 pin 1 (net VRAW) at F3: bend the leg flat along F3 → E3 (1 hole). Solder it at F3, E3 and cut it just after E3.
- U1 pin 2 (net GND) at F4: bend the leg flat along F4 → G4 (1 hole). Solder it at F4, G4 and cut it just after G4.
- U1 pin 3 (net 5V) at F5: bend the leg flat along F5 → E5 (1 hole). Solder it at F5, E5 and cut it just after E5.

## 21. Solder bridges – net VIN
- Make a solder bridge between adjacent pads C6 and B6.

## 22. Solder bridges – net GND
- Make a solder bridge between adjacent pads D5 and D4.
- Make a solder bridge between adjacent pads D6 and D5.

## 23. Inspect and test
- Trim any remaining leg ends. Look for solder splashes between neighbouring pads.
- With a multimeter in continuity mode, check each net:
- VIN: J1.1@C6, D1.2@B6
- VRAW: D1.1@B3, C1.1@H3, C2.1@D3, U1.1@F3
- GND: J1.2@D6, C1.2@H4, C2.2@D4, U1.2@F4, C3.2@H5, C4.2@J5, D2.1@E7, J2.2@D5
- 5V: U1.3@F5, C3.1@H6, C4.1@J6, R1.1@J7, J2.1@E5
- LED_A: R1.2@G7, D2.2@F7
- Then check that neighbouring nets are NOT connected (especially power vs GND).
