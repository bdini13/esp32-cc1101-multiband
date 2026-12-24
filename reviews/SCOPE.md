# Independent design review · Statement of work

**Question for the reviewers** — Would you spend money building five of this
exact revision for personal testing? Explain what must change first, what the
factory must confirm, and what only a physical prototype can answer.

Review the [frozen candidate](BASELINE.md), [requirements](../docs/01-requirements.md),
[pin map](../docs/03-pin-map.md), [A3 decisions and source links](../docs/06-A3-prototype-engineering.md)
and actual CAD. The goal is one compact ESP32 + CC1101 assembly, one selected
band at a time, 315/433/868/915 MHz, standalone 5 V USB power and computer
programming. The initial physical tests are receive-only.

## Who delivers what

| Ledger ID | Lead and supporting evidence | Required result |
|---|---|---|
| power | Electrical engineer with USB and switching power experience | Marked schematic, rail budgets, timing and measurement plan |
| rf | Sub-GHz RF engineer with matching and oscillator experience | Traced paths, design calculations, startup and four-band tuning plan |
| impedance | PCB fabricator's process engineer and RF/layout reviewer | Actual stackup, modeled widths, tolerances, annotated return paths |
| parts | Engineer plus assembler's buyer | Reconciled fitted list, dated sourcing table and substitution decisions |
| mechanical | Mechanical/layout reviewer plus fabricator and assembler | Dimensioned fit, process, stencil, drilling, placement and inspection decisions |
| independent | Named qualified reviewer independent of design implementation, with specialists as needed | System review, risk register and final recommendation covering all six areas |

A qualified lead may cover multiple areas. Identify a named person for each
assigned item. Disclose authorship, affiliations, conflicts, subcontractors and
AI assistance. A person implementing a change needs a different qualified person
to independently check that change. A designer may assess likely factory
risks, but the chosen supplier must confirm actual capability in writing.

## Return package for every assignment

1. Identify reviewer, relevant experience, date, role, assigned IDs, exact
   candidate commit, PCB and schematic hashes, scope version, tools, source
   files inspected and exclusions. Acknowledge any missing input immediately.
2. Complete one row per assigned ID using the [response sheet](response.csv)
   and [return instructions](ACCEPTANCE.md). Cite the exact report page, plot,
   calculation or supplier response, including for passes. Explicitly address
   every sub-question. Separate observations, calculations, assumptions and
   measurements. Document limits, units, operating corners, margins and sources
   by manufacturer, document revision and page or section.
3. Supply readable annotated schematic and PCB views, editable calculations,
   source reports and raw results where applicable. Locate each issue by
   reference, pin, net and layer or XY coordinate. Include newly discovered
   issues. For each, state severity, consequence, proposed remedy, who can fix
   it, how to verify, and which approvals a fix would affect.
4. Give a dated, attributable recommendation per assigned gate and a prioritized
   list of outstanding conditions. Include the [bench plan](BENCH.md) with
   proposed numerical acceptance limits. A desk review can approve a prototype
   experiment. Physical performance stays unmeasured until tested.
5. If contracted, return changes separately as editable KiCad sources, local
   libraries, generator edits, regenerated outputs, diff and before/after checks.
   For re-review, answer every issue ID, identify new hashes, residual risks and
   any regressions. Retain the original report and contrary evidence.

## Power · electrical engineer

### P01 · USB input and protection

Trace both orientations of J1, independent CC1/CC2 5.1 kΩ pull-downs, VBUS,
shield, fuse, ESD devices, clamp direction and return. Check attach current,
cable drop, surge and component ratings. Give permitted sources and worst-case
input voltage/current for each mode. Include fault and recovery behavior.

### P02 · CP2102N and J4 sequencing

Verify U5 pins, VBUS sensing, local supply, VIO, decoupling, reset, descriptor
programming and SUSPENDb polarity. Draw timing for open, AUTO 1–2 after
500 mA bus-powered readback, suspend/resume and EXT 2–3 without a host.
Check pre-configuration and suspend budgets separately. Define labeling,
unplug-before-moving instructions, recovery and bank idle shutoff tests.

### P03 · U7 startup and removal

Review [TPS22918](https://www.ti.com/lit/ds/symlink/tps22918.pdf) limits, CT,
rise time, discharge and reverse current. Compare C7 + C9 (4.8 µF nominal)
with C1 (22 µF) under bias. Analyze removal and rapid restart, inrush, upstream
USB capacitance and any need for isolation. Specify both probe points, time
scales and pass limits. Include unpowered UART, reset, GPIO and J3 backfeed.

### P04 · Buck and rail stability

Check AP63203WU-7 variant, pinout, bootstrap, feedback, layout, hot loops,
grounding, switching noise and startup. Show inductor saturation, ripple and
heating for XAL4030-472MEC, effective capacitance and ESR including C1/C2/C13,
bias, tolerance, aging and temperature. Assess light load, load steps, RF
ferrite/resonance and rail isolation. Recommend changes and margins.

### P05 · Current, copper and heat

Provide a rail-by-rail budget for startup, idle, programming, RX and a separately
identified Wi-Fi stress case. Include cable, F1 hot derating and resistance,
U7, conversion loss, vias, ground returns, temperatures and actual trace paths.
Disposition every narrow segment (60 on the public candidate, grouping equal
cases with a trace index is fine). Reconcile the 537 mA modeled example and
specify source, ambient, load, droop and thermal stop limits.

### P06 · ESP32 boot and serial interface

Check every U1 pin against the exact 8 MB module. Verify EN ramp and reset,
straps including GPIO0, button behavior, DTR/RTS polarity and simultaneous
assertion, U8 direction, enables and powered-off leakage. Check UART levels,
LED loads, flash pins and brownout recovery. Return pin and timing tables.

### P07 · Power acceptance procedure

Mark safe probe points and specify current limits, sequence, equipment, cold
start count, 0–500 mA step conditions and duration within the approved source
budget. Define steady and transient voltage, ripple, temperature, shutdown,
bank idle duration and restart criteria at the load. Include a stop on U1
supply below 3.0 V and check the [module operating range](https://www.espressif.com/sites/default/files/documentation/esp32-wroom-32e_esp32-wroom-32ue_datasheet_en.pdf).

## RF · sub-GHz engineer

### R01 · CC1101 pinout and supply

Cross-check U2 package, pin 1, exposed pad, grounds, DGUARD, RBIAS, internal
regulator decoupling, every supply and bypass loop against the [TI datasheet](https://www.ti.com/lit/ds/symlink/cc1101.pdf#page=27).
Draw current paths and returns. Address AVDD pins 14/15, C24, pin 9 to C22,
the ferrite and digital noise. Identify any needed reroute.

### R02 · SPI and safe startup

Trace CSn to GPIO21, TP7 and its reset-time bias. Assess adding a pull-up.
Check MISO ready timing, SCLK, MOSI, GDO0/2, logic levels, bus speed, timeout
and fault states. Review firmware against physical pins, high-impedance
intervals, pull strengths and unintended path selection during reset.

### R03 · Balun and differential launch

Verify B1 B0310J50100AHF pin 1 using the [TTM top view](https://cdn.ttm.com/repository/products/wireless-xinger/balun-transformers/B0310J50100AHF/B0310J50100AHF.pdf),
balanced/unbalanced pins, grounds, symmetry, land pattern and parasitics.
Compare TI's complex load at each band with the transformed impedance and
surrounding network. State model limitations and required measurements.

### R04 · Switch mapping and controls

Check both PE42442A-Z SP4Ts from package pads to firmware using the
[pSemi truth table](https://psemi.com/pdf/datasheets/pe42442ds.pdf).
Supply all V3/V2/V1 combinations for each chip, five 10 kΩ pulls, threshold
margins, boot 111 isolation and RF4 termination at 49.9 Ω. Check the X00
case, including a temporary 100 during non-atomic selector updates.
Trace U3 RF1 → U4 RF3 at 315, RF2 → RF2 at 433 and RF3 → RF1 at 868 and
915. Check IDLE, isolate, selector setup, settling, enable, calibration and
error recovery. Verify the project's minimum 50 µs waits against switch limits.

### R05 · Four-band matching and losses

Annotate each series and shunt element through L41, filters, both switches,
output tuning and SMA. Review fitted links, empty tuning pads, Q, self-resonance,
tolerance, pad stubs, coupling, branch isolation, loss and return loss at each
frequency. Address the shared upper path at both ends, absent D5, ESD exposure
and DC continuity to the switch. Require zero DC on the RF port.

### R06 · Crystal margin

Check the exact 26 MHz ABM8 option, pad rotation −37.5°, CL 10 pF, C31/C32
15 pF, stray capacitance, ESR, drive, startup margin and ppm budget versus
temperature, aging and receiver bandwidth. Inspect 4.299/3.994 mm routed paths,
nearby digital copper on all layers and ground returns at C31. Define a
low-loading frequency and cold-start test with limits and trim procedure.

### R07 · RF characterization design

Propose calibrated fixtures and accessible reference planes for matching,
path loss and isolation. Explain any cuts, sacrificial unit, coupon or rework
needed to measure internal paths. Specify four independent receive tests,
packet settings, input level, pass limits, uncertainty, tuning order and
regression tests. Price physical work separately. Leave TX disabled.

## Impedance · fabricator and layout reviewer

### Z01 · Factory process

Obtain the chosen factory's dated stackup for the actual four-layer order.
Compare nominal 1.6 mm ENIG, JLC04161H-7628, 0.2104 mm top dielectric,
Dk 4.4 and 35 µm top copper to its proposed build. Include layer order, finished
copper, plating, etch profile, mask, frequency-dependent material data and
tolerances. Record any change requiring rerouting.

### Z02 · 50 Ω RF geometry

Identify microstrip or coplanar geometry from real pours, side clearances and
ground stitching. Return field-solver inputs, nominal and tolerance corners
for 0.35 mm runs, 0.20 mm necks, pads, transitions and SMA launch. Explain
lumped sections separately. Mark needed width, gap or ground changes.

### Z03 · 90 Ω USB pair

Model the actual pair including 0.30 mm width and 0.20 mm nominal gap. Mark
uncoupled lengths, skew, ESD discontinuities, vias, D− bottom crossover,
reference changes and return stitching. Provide tolerances, acceptable
exceptions and corrections at the connector and bridge.

### Z04 · Returns and factory evidence

Overlay RF, clock, USB, SPI, switch control and buck loops on reference planes.
Inspect L2 ground continuity, voids, antipads and bottom-layer reference at
transitions. Obtain written impedance targets, achievable tolerances, coupon
or test-report availability, exceptions, process cost and acceptance method.
No unreviewed factory trace edits.

## Parts · engineer and assembler

### B01 · Reconcile exports

Match native schematic BOM, draft BOM, routed placement file and assembler
import by reference, value, footprint, side and quantity. Return a difference
table including duplicate and missing parts. Explain the initial 122 versus
94 discrepancy. Require exact agreement on the intended population before release.

### B02 · Population and loose parts

Confirm C8, C43, C46, C48, C50–C54, D5 and J3 stay empty, TP1–TP12 stay bare
and five power flags are logical only. Verify the zero-ohm links at L43,
L46, L47, L49, L50 and R41. Confirm J4 header fitted, one loose compatible shunt per unit, and parts
for five units (baseline 94 × 5 = 470 fitted positions plus five shunts).
List setup attrition, extras and tuning stock separately.

### B03 · Exact component choices

Return a row per manufacturer part number with ordering suffix, package,
tolerance, rating, derating, polarity, temperature range and footprint match.
Check all 51 proposed part groups including generic Q1/Q2, ESP32 flash size,
CC1101RGPR, switch, balun, crystal, RF passives, regulator and connectors.
State the source drawing and any pin or value discrepancies.

### B04 · Sourcing and quote

Provide dated distributor or assembler evidence, available quantity, origin,
lifecycle, minimum buy, packaging, unit and extended cost, lead time, shortages,
quote validity and traceability for each item. Identify consignment, sourcing
risks and unpriced items. Separate one-time charges from recurring costs.

### B05 · Substitutions

Return a locked approved list or a deviation schedule, including an explicit
statement if none. Compare proposed replacements pin by pin and by electrical,
RF, mechanical and sourcing impact. Identify required retests and obtain
engineer and owner acceptance before any substitution.

## Mechanical and assembly · layout reviewer, fabricator and assembler

### M01 · Fit and access

Overlay manufacturer drawings for HRO TYPE-C-31-M-12, Amphenol 132134 vertical
standard SMA female, module, J4, buttons and four M2.5 mounts. Verify pin 1,
gender, slots, finished drills, tabs, board thickness, mating depth, cable and
antenna clearance, fasteners, strain and tool access. Check a dimensioned 1:1
print or physical fit sample. Identify anything left for first-article fitting.

### M02 · Module antenna and panel

Verify the 90 × 36 mm base, 6.45 mm antenna overhang and at least 42.45 mm
overall width before clearances. Overlay antenna keepout on every layer and
inspect nearby metal, case, copper, routing, panel rails, tooling, fiducials,
breakaway edges and depaneling stress. Return a proposed panel drawing.

### M03 · Drills and exposed copper

Audit drill edges against pads and mask, including tolerance and registration.
Confirm resin filling and copper capping at C21.1 (46.5, 18.9) and U5.25
(16, 19.4) in mm from top left, Y down. Address C13.2 and C31.2 overlaps
and 0.075/0.080 mm nominal gaps at U2.9/R60.2. List each exception, process,
inspection method and added cost. Include every nearby via.

### M04 · Thermal holes and paste

Classify all nine 0.20 mm holes at U2.21 and twelve at U1.39 separately from
free vias. Four U2 corner centers fall inside nominal paste apertures. Provide
mask and stencil overlays, aperture and paste coverage, thickness, fill or
wicking controls, exposed-pad grounding, void limits, X-ray plan and rework
criteria. Include U3/U4/U5 and empty footprints.

### M05 · Placement and polarity

Verify each footprint, toe and heel clearance, courtyard, solder access and
component height. Reconcile origin, units, side, rotations and centroid with
the assembler preview. Annotate J1/J2/J4, B1, U1–U8, Y1, transistors, diodes,
LED polarity and pin-one markings. Explain the assembler's Y1 angle conversion.

### M06 · Test access and labeling

Return a probe map for power, UART, SPI, GDO and switch controls. Resolve
access to +3V3_USB, +3V3_RF, VBUS_SWITCHED, UART RX, RF_DISABLE and RF_OUT0/1.
Identify alternate probe sites, fixtures or required pads. Mark J3.6/7 as
RF debug connections and make J4 pin 1, AUTO and EXT unambiguous.

### M07 · Manufacturing release review

Inspect final plots, mask and paste layers, board outline, copper clearances,
annular rings, slots, plated and non-plated drills, silkscreen, assembly
drawings, stencil and preview. Confirm mixed SMT and through-hole assembly,
USB shell and SMA soldering, inspection reports, yield risks, programming
access and first-unit hold. Return written factory disposition of every
manufacturability exception against the exact package hash.

## Independent · lead human reviewer

### I01 · Independent reconstruction

Confirm authorship, competence, conflict disclosures and exact inputs. Open
the native files, trace the system from USB to radio and compare each
requirement to evidence. Report additional failure modes beyond this list.
Include design-to-firmware discrepancies and unverified assumptions.

### I02 · Independent checks

Repeat electrical and design-rule checks, zone refill, connectivity, BOM and
pin/footprint checks. Record tools, versions, logs, exclusions, ignored rules
and any differences from published results. Check actual route lengths,
returns and pad-edge distances beyond automated center checks.

### I03 · Failure analysis

Consider wrong jumper position, brownout, rapid power cycling, unpowered I/O,
bank cutoff, incorrect assembly, missing crystal startup, stuck SPI, unsafe
switch states and poor matching. State severity, detection method, corrective
action, residual risk, owner and whether each blocks a build or later use.

### I04 · Cross-discipline decision

Reconcile all five specialist responses, supplier constraints and changes.
Resolve contradictory results or mark them open. Identify any missing coverage
and every exception that affects feasibility, cost or validation. Check the
final supplier package against the reviewed CAD and approved parts.

### I05 · First-article acceptance plan

Approve a test matrix with numeric pass and stop criteria, instruments,
fixtures, sample sizes, conditions, raw evidence, responsible technician and
repair/retest rules. Distinguish board 01 characterization from five serial
screens. Require both standalone sources, AUTO setup and four receive results.

### I06 · Final disposition and recheck

Return a dated, attributable recommendation for this exact revision, a
complete closure table of original and new issues, unresolved dependencies,
accepted prototype uncertainties, limitations and evidence requiring review
after changes. State **hold**, **revise and recheck**, or **recommend a
controlled prototype build**. Identify the signatory for every gate.
Only the owner can authorize an order.
