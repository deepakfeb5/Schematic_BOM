# BOM and Symbol Checklist

## BOM Completeness
- Every schematic reference designator exists in the BOM
- Every BOM reference designator exists in the schematic/netlist
- Quantity matches grouped reference designators
- MPN is present for all ICs, connectors, crystals, RF parts, regulators, and critical passives
- Manufacturer name is present where required
- Description is clear and searchable
- Value field is populated for R, C, L, ferrite bead, crystal, fuse, and diode parts
- Package/case is specified
- Footprint field is specified
- Symbol field is specified
- Datasheet PDF or datasheet URL is attached for all critical parts
- DNP / DNI / NC parts are clearly marked
- Alternate parts are listed where required
- Lifecycle status is checked for critical parts
- RoHS/REACH status is checked if production is planned
- Temperature grade is suitable for the product
- Voltage/current/power ratings are sufficient
- Tolerance is specified for resistors, capacitors, inductors, and timing parts

## Symbol Checklist
- Symbol name matches selected part or generic symbol usage is intentional
- Symbol pin numbers match datasheet
- Symbol pin names match datasheet
- Symbol pin electrical types are correct
- Power pins are visible or intentionally hidden
- Hidden power pins do not create unexpected power connections
- No-connect pins are explicitly marked
- Thermal pad / exposed pad pin exists when required
- Thermal pad net connection matches datasheet recommendation
- Multi-unit symbols have correct unit grouping
- Swappable pins are correctly marked or disabled
- Passive symbol orientation is clear where polarity matters
- Polarized capacitor/diode/LED symbols show polarity clearly
- Connector symbols show correct pin order and orientation
- RF connector symbols identify signal and shield/ground pins clearly
- Test points and debug connectors have clear net labels
- Symbol has datasheet field populated
- Symbol has footprint field populated
- Symbol has MPN/manufacturer fields populated where supported

## Symbol-to-Footprint Consistency
- Symbol pin count matches footprint pad count
- Symbol pin numbers match footprint pad numbers
- Exposed pad exists in footprint if symbol/datasheet requires it
- NC pins in symbol map correctly to NC pads in footprint
- Connector pin numbering matches footprint orientation
- Package style in BOM matches footprint name
- Footprint courtyard and 3D model are reviewed
- RF/coax footprint launch geometry is reviewed manually
- Mechanical pins/shields/tabs are represented correctly

## Database / Part-DB Fields
- Part category is assigned
- Storage/location field is assigned if inventory tracking is used
- Manufacturer part number is normalized
- Supplier part number is added where available
- Datasheet attachment is linked
- Symbol library reference is stored
- Footprint library reference is stored
- Package/case field is stored
- Electrical parameters are stored as searchable fields
- Pin list is stored for ICs/connectors where available
- Notes field contains special layout or assembly warnings
