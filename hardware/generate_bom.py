#!/usr/bin/env python3
"""Write hardware/bom.csv: every schematic footprint with its exact part number."""
import csv
from pathlib import Path
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
EXACT = {
    "U1": "ESP32-WROOM-32E-N8", "U2": "CC1101RGPR",
    "U3": "PE42442A-Z", "U4": "PE42442A-Z",
    "U5": "CP2102N-A02-GQFN24", "U6": "AP63203WU-7",
    "U7": "TPS22918DBVR", "U8": "TXU0202DCUR",
    "U9": "SN74LVC2G125DCTR", "U10": "LM66100DCKR", "U11": "TPS3808G33DBVR",
    "L1": "FXL0420-4R7-M", "R78": "RC0402JR-070RL",
    "D3": "19-217/GHC-YR1S2/6T", "D4": "19-217/GHC-YR1S2/6T",
    "B1": "B0310J50100AHF", "D1": "USBLC6-2SC6",
    "D2": "PESD5V0S1UL,315", "Q1": "MMBT3904-7-F", "Q2": "MMBT3904-7-F",
    "J1": "TYPE-C-31-M-12", "J2": "BWSMA-KWE-Z001",
    "Y1": "ABM8-26.000MHZ-10-D-1-G-T",
    "F1": "MF-NSMF075-2", "FB1": "BLM18AG601SN1D",
    "SW1": "KMR221NGLFS", "SW2": "KMR221NGLFS",
    "L40": "LQW15AN2N2C10D", "L41": "LQW15AN10NG00D", "L52": "LQW15AN10NG00D",
    "L43": "LQW15AN22NG00D", "L48": "LQW15AN22NG00D", "L51": "LQW15AN22NG00D",
    "L45": "LQW15AN5N6B80D", "L46": "LQW15AN3N6B80D",
    "R1": "RC0603FR-075K1L", "R2": "RC0603FR-075K1L",
    "R3": "RC0603FR-071KL", "R4": "RC0603FR-071ML",
    "R5": "RC0603FR-0722K1L", "R6": "RC0603FR-0747K5L", "R10": "RC0603FR-0710KL",
    "R11": "RC0603FR-071KL", "R12": "RC0603FR-07330RL",
    "R13": "RC0603FR-07330RL", "R14": "RC0603FR-071KL", "R20": "RC0603FR-0710KL",
    "R21": "RC0603FR-0710KL", "R30": "RC0402FR-0756KL",
    "R31": "RC0603FR-0710KL", "R32": "RC0603FR-0710KL",
    "C5": "CC1206KKX7RCBB472", "C75": "CC0603KRX7R7BB105",
    "C44": "CC0402BRNPO9BN1R2", "C47": "CC0402BRNPO9BN1R2",
    "C45": "CC0402CRNPO9BN8R0", "C48": "CC0402CRNPO9BN8R0", "C49": "CC0402CRNPO9BN8R0",
    "C46": "CC0402JRNPO9BN100",
    "C15": "CC0402KRX7R9BB103", "C70": "CC0402KRX7R9BB103",
    "R62": "RC0402FR-07100KL", "R74": "RC0603FR-071KL",
    "R79": "RL0805FR-070R47L", "R80": "RC0402FR-074K7L", "R81": "RC0402FR-074K7L", "R82": "RC0603FR-07330RL",
    "D5": "PESD5V0F1BL,315", "J3": "PZ254V-11-10P", "J5": "SM04B-SRSS-TB(LF)(SN)",
}
for ref in ("C1", "C2", "C13", "C77", "C78"):
    EXACT[ref] = "CC1206MKX5R8BB226"
for ref in ("C11", "C20"):
    EXACT[ref] = "CC0603KRX5R6BB106"
for ref in ("C31", "C32"):
    EXACT[ref] = "CC0402JRNPO9BN150"
for ref in ("C40", "C41", "C62"):
    EXACT[ref] = "GRM1555C1H101JA01D"
for ref in ("R33", "R34", "R35", "R36", "R72", "R73"):
    EXACT[ref] = "RC0603FR-0710KL"
for ref in ("R71", "R76", "R77"):
    EXACT[ref] = "RC0603FR-07100KL"
for ref in ("R60", "R61", "R83", "R84"):
    EXACT[ref] = "RC0402FR-0749R9L"
for ref in ("L42", "L44", "L47", "L49", "L50"):
    EXACT[ref] = "RC0402JR-070RL"
for ref in ("C4", "C6", "C7", "C10", "C12", "C14", "C21", "C22", "C23", "C24", "C25", "C26", "C30", "C60", "C61", "C71", "C72", "C73", "C74", "C76"):
    EXACT[ref] = "GRM155R71C104KA88D"
for ref in ("C3", "C8", "C9"):
    EXACT[ref] = "GRM188R61A475KE15D"


def main():
    root = ET.parse(HERE / "esp32-cc1101-multiband.xml").getroot()
    rows = []
    for comp in root.findall("components/comp"):
        ref = comp.attrib["ref"]
        value = comp.findtext("value", "")
        footprint = comp.findtext("footprint", "")
        if not footprint:
            continue
        dnp = "DNP" in value.upper()
        bare_pad = ref.startswith("TP")
        populated = not dnp and not bare_pad
        status = "VERIFY_STOCK_AND_ASSEMBLY" if ref in EXACT else "SELECT_EXACT_PART"
        notes = ""
        if ref.startswith(("C", "L", "R")):
            notes = "Verify selected tolerance, voltage/current rating and applicable DC-bias derating."
        if (ref.startswith("L") and ref != "L1") or (ref.startswith(("C", "R")) and 40 <= int(ref[1:]) <= 54):
            notes = "Radio filter value chosen by simulation. Change it only after measuring a real board."
        if ref == "J2":
            notes = "BAT Wireless standard SMA female, right angle, through-hole, 50 ohm. Barrel points off the top edge."
        if ref == "J1":
            notes = "HRO base M-12 variant; do not substitute M-12A/B/C without drawing review."
        if ref == "D2":
            notes = "Nexperia SOD-882, 5 V unidirectional clamp on the USB supply."
        if ref == "Y1":
            notes = "26 MHz, four pads, CL 10 pF, ESR 50 ohm, +/-10 ppm; +/-15 ppm over -40 to +85 C. Startup and load trim pending."
        if ref in ("C31", "C32"):
            notes = "15 pF C0G starting value uses TI typical 2.5 pF total stray: 15/2+2.5=10 pF. Measure/trim."
        if ref == "F1":
            notes = "Bourns 1206, hold 0.75 A at 23 C, 6 V. NOT a USB current limiter; test fault/thermal behavior."
        if ref == "FB1":
            notes = "Murata 0603, 600 ohm at 100 MHz, 0.5 A, DCR <=0.38 ohm."
        if ref == "U6":
            notes = "Fixed 3.3 V buck; input must stay >=3.8 V. 2 A IC rating is NOT USB/board capacity."
        if ref == "U8":
            notes = "Dual-supply UART isolation; VCCA=USB3V3, VCCB=main3V3; OE=ESP_EN. Do not substitute a single-supply buffer."
        if ref == "U9":
            notes = "Main-domain DTR/RTS buffer with Ioff; both Q1/Q2 bases and emitters must use buffered signals."
        if ref == "U10":
            notes = "Ideal diode after U7; CE tied to own VOUT for reverse blocking. ST/NC grounded; QOD only discharges pre-diode node."
        if ref == "U11":
            notes = "3.07 V supervisor; CT open gives a 12 to 28 ms reset delay. Q1 and SW1 drive MR, RESET drives ESP_EN."
        if ref in ("SW1", "SW2"):
            notes = "C&K KMR221NG LFS, silver contact rated from 1 mA; the 1k pullups R11 and R74 give 3.3 mA. NG = no ground terminal; do not fit KMR221G."
        if ref == "C9":
            notes = "Bulk capacitor at U5 pin 7, next to C7."
        if ref == "C75":
            notes = "Local 1 uF input bypass for U7."
        if ref == "C10":
            notes = "U11 supply bypass, not an ESP_EN timing capacitor."
        if ref in ("C15", "R14"):
            notes = "Interference filter at the ESP32 reset pin. R14 limits what U11 has to discharge."
        if ref in ("R82", "R83", "R84"):
            notes = "Series resistor at the driving pin; slows the edges of a long line."
        if ref in ("C40", "C41", "C62"):
            notes = "Murata C0G100pF50V +/-5% RF DC block; verify complete RF path with device models and conducted measurements."
        if ref in ("C1", "C2", "C13"):
            notes = "22uF 25V X5R 1206, chosen for DC-bias margin."
        if ref == "L1":
            notes = "Molded 4.7uH +/-20%, 105 mohm DCR, 3 A saturation."
        if ref == "R78":
            notes = "Fitted 0 ohm link: the main rail starts on a wall adapter or a computer."
        if ref == "C76":
            notes = "Buck input high-frequency bypass, directly at U6 pins 3 and 4."
        if ref in ("R79", "C77", "C78"):
            notes = "Plug-in damper: keeps cable ringing below U5's 5.8 V limit in simulation. Do not omit."
        if ref in ("R62", "D5"):
            notes = "Antenna static bleed and low-capacitance bidirectional ESD clamp at the SMA."
        if ref in ("U3", "U4"):
            notes = "30 MHz to 6 GHz switch; its rating does not validate the complete RF chain."
        if dnp:
            status = "DNP_DEFAULT"
        if bare_pad:
            status = "PCB_FEATURE_NO_PURCHASE"
        rows.append({
            "Reference": ref, "Value": value, "Footprint": footprint,
            "Proposed part": EXACT.get(ref, ""), "DNP": "yes" if dnp else "no",
            "Qty per board": int(populated), "Qty for five": 5 * int(populated),
            "Status": status, "Notes": notes,
        })
    with (HERE / "bom.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    print(f"BOM: {len(rows)} schematic footprints; quantities exclude spares, DNP and bare pads")


if __name__ == "__main__":
    main()
