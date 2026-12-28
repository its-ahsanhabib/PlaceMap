# PlaceMap

A hand-assembly helper for Altium, KiCad, Eagle, Fusion and EasyEDA boards, and for
any other board from its Gerber and pick-and-place files.
Pick a part in the list and every place it goes lights up on the board. Step
through them one by one and tick each one off as you solder it, or work from a
full interactive BOM table.

**Open it: <https://itsahsan.me/PlaceMap/>**

Everything runs in your browser. Your PCB and BOM never leave your computer.

## Use it

1. Open the page in Chrome or Edge.
2. Load your design:
   - **Open project folder** finds the board and its BOM by itself.
   - **Open PCB file** opens one board file, a zip, or a set of Gerber files.
   - **Add BOM** adds a `.xlsx`, `.csv`, `.tsv` or `.txt` BOM.
   - You can also drag a folder or files onto the page.

| Program | File |
|---|---|
| Altium Designer | `.PcbDoc`, saved as PCB Binary File, not ASCII |
| KiCad | `.kicad_pcb` |
| Eagle 6 or newer, Fusion Electronics | `.brd`, `.fbrd` |
| EasyEDA Standard | `.json` from **Document > EasyEDA File Source** |
| Allegro and others | the generic `.json` of [InteractiveHtmlBom](https://github.com/openscopeproject/InteractiveHtmlBom/wiki/Usage) |
| Any other program, such as EasyEDA Pro | Gerber, drill and pick-and-place files, loose or in a zip |

In Eagle files, copper areas are shown as
drawn, without the gaps around other nets.

The website opens the board you used last. **Close board** at the top takes you back
to the start screen, and that board no longer opens by itself. Its ticks are kept for
when you open it again. On the first visit, choose **Show demo**
to try it with a sample board. After the first visit it also works
offline, and you can install it as an app from the browser's address bar or menu.

### Gerber and pick-and-place files

Use the program's own board file when you can; it holds more. Otherwise open these
together, as a folder, a zip or several selected files:

- top and bottom copper, solder mask and silkscreen, and the board outline
- the drill files
- the pick-and-place file, also called centroid, CPL or position file: a table with
  a designator, X and Y, and ideally the rotation, side, value and footprint
- the BOM, if you have one

Some programs, such as KiCad, write part and net names into the Gerber files. Then
every pad goes to the right part, and the pick-and-place file is optional.

Without those names, PlaceMap matches pads to parts by position. It also finds a
different zero point or a mirrored bottom side by itself. This is a good guess, not
a certain one: check a few parts before you solder. Large connectors can miss some
pads, there are no net names, and pin 1 is not marked.

### One-click launcher (Windows)

1. On the website, choose **About > Launcher (.bat)** and save `PlaceMap.bat` in
   your PCB project folder. It finds Altium, KiCad, Eagle and Fusion boards; open
   `.json` boards and Gerber files from the page instead.
2. Double-click it. The page opens with the board and BOM already loaded.

It looks in that folder and its subfolders, writes the finished page to
`%LOCALAPPDATA%\PlaceMap`, and never changes your project files. Run it again
after you change the PCB or BOM. Browsers, email and chat apps may warn about or
block `.bat` files. If so, use **About > Portable page (.html)**, which is the
whole app in one file.

## At the bench

| Action | Key or button |
|---|---|
| Tick this part and go to the next | **Placed, go next** or Space |
| Move without ticking | Left / Right arrow |
| Move to the next or previous group | Down / Up arrow |
| Turn the board over | **Top** / **Bottom** or F |
| Show both sides together | **Both** or B |
| Rotate the view 90 degrees | **Rotate** or R |
| Follow the current part | **Zoom to part** |
| Pan and zoom | Drag and scroll, or pinch |
| Find a part | Search a value (`10k`), designator (`C12`) or LCSC number (`C1691`) |
| Mark a problem, such as a missing or damaged part | **Problem** or P |
| Start the next PCB of a batch | Board list > **Add a board** |
| Remove the ticks of this board | **More > Clear ticks** |

The red dot in the close-up is pin 1. PlaceMap finishes one side first and
always goes to the nearest part next. Ticks are saved in the browser for each
board, so a different browser, or clearing browser data, starts with no ticks.

## Interactive BOM

Choose a layout with the four buttons at the top: **Steps** (one part at a time),
**Beside** or **Below** (table next to or under the board) or **Table** (table only). Drag the border between two panels to resize them,
and double-click it to reset. Drag the line under the close-up to make the close-up
bigger. Each layout keeps its own sizes. In the table you can:

- Tick **Sourced** and **Placed** separately, for a whole row at once.
- Click a heading to sort. Values sort by size, so 4k7 comes before 10k.
- Use **Columns** to choose columns, including extra fields from your KiCad board
  or BOM, and to change how parts are grouped.
- Use **More > Export BOM** to save what the table shows as a `.csv` file.

Pick **SMD only** or **Through-hole only** above the list to do one kind first.

**Show**, above the board, turns pads, pin 1 marks, silkscreen, references, values,
tracks and copper zones on or off. Type a net name there to highlight the net, or
turn on tracks and click a pad or track. Only the top and bottom copper is shown.

**Do-not-place parts** are hidden from the list and crossed out on the board. They
are found from KiCad's own setting, a `DNP` or `Fitted` column in the BOM, or
`DNP` / `DNI` / `DNF` in the value or reference. Eagle's current variant is used too.

**Altium variants** come from the `.PrjPcb` file. Open the project folder, use the
launcher, or open the `.PrjPcb` after the board. Then choose the variant at the top:
parts that are not fitted are crossed out, and parts with an alternate show its
value. It starts with the variant that was active in Altium. Ticks stay when you
switch.

## Building several boards

The board list next to **Start timer** holds a batch. Each board has its own ticks,
problem flags and build time. Notes and **Sourced** ticks are shared by all boards.
**Problems and notes** shows only the parts you marked.

For through-hole resistors, the colour bands are shown for 5 % (four bands) and
1 % (five bands).

## Printing

**Print** at the top, also under **More**, makes an assembly sheet with both sides of the board and the parts list,
with boxes to tick by hand. It can add a picture for every row. It uses the filters
and order you have on screen.

## Sharing and moving between devices

**Share** at the top does two things:

- **Save shareable page** makes one HTML file with the board and BOM inside. Send it
  to anyone: it opens in a modern browser without internet. Anyone who gets the
  file can see everything in it. You can leave out tracks, zones and net names.
- **Save ticks** and **Load ticks** move your progress between a PC and a tablet.

## BOM format

Any table works if it has a Designator or Reference column. These are used too
when present:

- **Value:** Name, Comment, Value, Part, MPN or Description
- **Part number:** an LCSC or JLC column first, otherwise Supplier Part, Part Number or MPN
- **Footprint:** Footprint or Package

**Only parts in BOM** hides board parts that are not in the BOM.

## Development

`index.html` is the single source of the app; there is nothing to install except
Python 3 and Chrome or Edge for the test.

```
python tools/build.py   # makes the website, launcher and portable page in dist/
python tools/test.py    # checks them in headless Chrome
```

Every push to `main` builds, tests and publishes the site to GitHub Pages. This
needs one setting, once: **Settings > Pages > Source: GitHub Actions**.

## Credits

PlaceMap was created by **Erfan Mahmud Tushar**
([@TheSnowFall](https://github.com/TheSnowFall)), who kindly handed this version
over to be developed further. Thank you!

The direction of this project is inspired by
[InteractiveHtmlBom](https://github.com/openscopeproject/InteractiveHtmlBom).

Third-party files: the [Barlow](https://github.com/jpt/barlow) fonts
([SIL OFL 1.1](fonts/OFL.md)) and a [KiCad](https://www.kicad.org) demo board
([CC BY-SA 4.0](demo/README.md)).
