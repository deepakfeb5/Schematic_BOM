# Schematic Checklist

## General
- CAD ERC clean or exceptions signed off
- Symbols match manufacturer datasheets
- Footprints/packages match selected parts
- Thermal pads connected correctly
- All no-connect pins intentionally marked

## BOM and Database
- Every schematic reference exists in BOM
- Every BOM reference exists in schematic/netlist
- MPN, value, description, package, footprint, and symbol fields are populated where applicable
- Datasheet link/PDF is attached to critical parts
- Part-DB import bundle reviewed before database update

## Power
- Power inputs identified
- Power rails named clearly
- Regulator VIN/VOUT/GND pins verified
- Regulator EN pins not floating
- Regulator FB/ADJ networks verified
- Input/output capacitors present on regulators
- IC decoupling capacitors present
- Power rail load/current budget reviewed
