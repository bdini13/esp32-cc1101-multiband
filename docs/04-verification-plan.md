# Rev A3 verification plan

Follow the [roadmap](../ROADMAP.md) in order. The independent
[review specification](../reviews/SCOPE.md) contains the detailed electrical,
RF, assembly and manufacturing checks. [Earlier A2 work](05-A2-routing-and-validation.md)
and [the archived A1/A2 checklist](https://github.com/bdini13/esp32-cc1101-multiband/blob/c376e52b40bca0a3dd3e7e043d306d257273e0f8/docs/04-verification-plan.md)
remain historical references.

## Repeatable checks

Use the [frozen design](../reviews/BASELINE.md) in a clean checkout. Follow
[REBUILD](../hardware/REBUILD.md) for tool versions and environment variables.
Set REVIEW_KIT to the absolute path of the trusted reviews directory on the
documentation branch if your design checkout predates it. Preserve the original
reports. The commands below write local results into ignored tmp directories
or the PlatformIO build directory. Run each check and inspect its exit status.

```sh
mkdir -p tmp
REVIEW_KIT="${REVIEW_KIT:-$PWD/reviews}"
python3 tools/test_preflight.py
python3 tools/test_firmware.py
"$KICAD_PYTHON" tools/test_connectivity.py
"$KICAD_PYTHON" tools/test_route_metrics.py
pio run -d firmware/bringup
"$KICAD_CLI" pcb drc --refill-zones --all-track-errors --severity-all --format json \
  -o tmp/refill.json hardware/A3-routing-candidate.kicad_pcb
"$KICAD_PYTHON" "$REVIEW_KIT/inspect_a3.py" . "$KICAD_CLI" > tmp/inspection.json
python3 tools/preflight.py --kicad-cli "$KICAD_CLI" \
  --kicad-python "$KICAD_PYTHON" --output tmp/preflight.json
```

- [ ] Confirm the full candidate SHA, PCB, project and schematic hashes and
      tool versions. Confirm clean checkout before and after. For documentation
      changes also run `python3 tools/check_publication.py` after staging.
- [ ] Review fresh schematic electrical rules, refilled design rules, exclusions,
      ignored checks, unrouted nets, pad-by-pad netlist parity, 180 artifact and
      six routing checks. Compare the [published results](../reports/preflight-A3.json).
      Resolve discrepancies without relaxing constraints to obtain a pass.
- [ ] Examine the [supplemental inspection](../reviews/inspect_a3.py) output.
      At the public baseline it exits **2** for the 28 extra native BOM entries.
      Compare populated references, quantities, values, footprints and DNP flags.
      Require exact agreement before ordering.
- [ ] Review J4, RF series pad pairs, supply paths and nearby holes manually.
      The supplemental script checks nominal top SMD copper versus free via
      drill edges within 0.125 mm and separately samples U1/U2 footprint holes.
      This distance is a reporting window. The supplier must set process limits.
      Geometry findings do not change the script's normal exit status.
- [ ] Confirm firmware build and host tests. The diagnostic image keeps both
      SP4Ts isolated. Use a separately reviewed image for the RX tests.
- [ ] Read every preflight blocker. The public A3 baseline returns **2** for
      six pending human/supplier reviews with zero machine-screen failures.
      Return 1 indicates an execution error. Return 0 still requires the
      [evidence audit](../reviews/ACCEPTANCE.md) and separate owner decision.

## Manufacturing and physical validation

1. Obtain decisions on the final candidate from the qualified reviewers,
   fabricator and assembler. Recheck all release files, revisions and the
   supplier preview. Reconcile changes before approving a quote.
2. Follow the [first-board and batch record](../reviews/BENCH.md). Keep J4
   open for bridge setup, use AUTO for programming, then test EXT on verified
   standalone 5 V power. Always disconnect power before moving J4.
3. Require measured power, crystal and four-band receive results. Keep transmit
   disabled. Record rework and repeat affected tests before any batch release.
4. Archive the tested configuration. For a respin, revise generators, design
   files, BOM and test plan together and return to independent review.
