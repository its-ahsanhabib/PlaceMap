# PlaceMap

A hand-assembly helper for Altium (`.PcbDoc`) and KiCad (`.kicad_pcb`) boards.
Pick a part in the list and every place it goes lights up on the board. Step
through them one by one and tick each one off as you solder it.

Everything runs in your browser. Your PCB and BOM never leave your computer.

## Use it

1. Open the page in Chrome or Edge.
2. Load your design:
   - **Open project folder** finds the board and its BOM by itself.
   - **Open PCB file** opens one `.PcbDoc` or `.kicad_pcb` file.
   - **Add BOM** adds a `.xlsx`, `.csv`, `.tsv` or `.txt` BOM.
   - You can also drag the project folder onto the page.

Altium files must be saved as PCB Binary Files, not ASCII.

## At the bench

| Action | Key or button |
|---|---|
| Tick this part and go to the next | **Placed, go next** or Space |
| Move without ticking | Left / Right arrow |
| Turn the board over | **Top** / **Bottom** or F |
| Rotate the view 90 degrees | **Rotate** or R |
| Follow the current part | **Zoom to part** |
| Pan and zoom | Drag and scroll, or pinch |
| Find a part | Search a value (`10k`), designator (`C12`) or LCSC number (`C1691`) |
| Clear ticks for the next PCB | **Start a new board** |

The red dot in the close-up is pin 1. PlaceMap finishes one side first and
always goes to the nearest part next. Ticks are saved in the browser for each
board, so a different browser, or clearing browser data, starts with no ticks.

## BOM format

Any table works if it has a Designator or Reference column. These are used too
when present:

- **Value:** Name, Comment, Value, Part, MPN or Description
- **Part number:** an LCSC or JLC column first, otherwise Supplier Part, Part Number or MPN
- **Footprint:** Footprint or Package

**Only parts in BOM** hides board parts that are not in the BOM.

## Credits

PlaceMap was created by **Erfan Mahmud Tushar**
([@TheSnowFall](https://github.com/TheSnowFall)), who kindly handed this version
over to be developed further. Thank you!

The direction of this project is inspired by
[InteractiveHtmlBom](https://github.com/openscopeproject/InteractiveHtmlBom).
