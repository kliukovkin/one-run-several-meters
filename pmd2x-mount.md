# How to mount the PMD2X in the gaming PC properly (task 0989, 2026-12-24)

His words, 2026-12-22 evening PT, while he built the server (`work/shadow/inbox/feed-2026-12-23.jsonl:121-123`):
«может эту пластину можно было как-то там нормально приделать … Которая в PC сейчас находится для замеров всего».
This page is from the maker's page and our own notes only. Nothing was ordered, and no one touched the PC (he plays on
it; HOLD stays).

## Which board this is

- What we have is an **ElmorLabs PMD2X**, the newer model, not the older PMD2. ElmorLabs order №10060, PMD2X $109
  (`roadmap-updates.md` §1). On first connection the board announced itself as `"ElmorLabs PMD2X\0"`, model byte 0x17
  (`e1-pmd2x-first-light-2026-12-05.md`). So the right source is the PMD2X page, not the PMD2 manual.
- How it sits now (`e1-pmd2x-first-light-2026-12-05.md`, set up by him on 2026-12-05): «на 4 металлических стойках на
  полке кожуха БП под видеокартой; экран, ESP32 (XIAO) и подставка не ставились». Nothing fixes it to the case.
  The same note says the rear compartment of the case is too small for the board. Since the 0562 night run
  (2026-12-22) the BENCHLAB slot adapter is also in place under the card.

## Measurements and their source

Source: the maker's product page, https://elmorlabs.com/product/elmorlabs-pmd2x-power-measurement-device-2x/ (read
2026-12-24, sections "Specification" and "Bundle").

| What | Value | Source |
|---|---|---|
| Size with its acrylic case | 145 x 120 x 28 mm (W x H x D, board + acrylic) | maker's page |
| Standoffs on the back (back acrylic sheet) | 4x M3, 6 mm, "with thread 6mm" (male-female) | maker's page |
| Pillars on the front (front acrylic sheet) | 4x M3, 14 mm | maker's page |
| Screen pillars | 4x M2.5, 12 mm | maker's page |
| Screws | 9x M3 x 5 mm (front and back sheets), 9x M2.5 x 5 mm (screen) | maker's page |
| Also in the box | 1x Velcro strap, 1x adjustable stand, front and back acrylic sheets | maker's page |
| Mounting thread of the corner holes | M3 (the M3 standoffs screw into them) | maker's page, our reading |
| Hole diameter | probably 3.2 mm, the usual clearance hole for M3 | **our guess; the maker does not give it** |
| Hole spacing (centre to centre) | **not known**: no drawing, manual or STEP file is published (the page links only the PMD software and the Python example on GitHub) | — |
| Thickness of the back acrylic sheet | **not known** | — |
| Case of the gaming PC | **not known**: no file in docs/ or work/ names it | — |
| Case wall and PSU shroud: steel or aluminium | **not known** | — |

The maker gives no way to mount it in a case and no instructions for the strap or the stand.

### What he can measure in a minute (with the PC off and unplugged)

1. **Hole spacing:** a ruler from the centre of one corner standoff to the centre of its neighbour, along the long
   side and then the short side. Two numbers in mm.
2. **The case:** the name on the front or top of the case, on the sticker inside, or on its box or order. One photo
   is enough.
3. **Steel or not:** hold any fridge magnet to the top of the PSU shroud and to the side panel behind the
   motherboard. It sticks: steel. It does not: aluminium or plastic, and way 2 below cannot be used there.
4. **Back sheet in place?** Look whether the clear sheet is screwed under the board. If not, find it in the PMD2X box.
   Its thickness: a ruler on its edge (about 2-3 mm is typical for such kits; this is a guess).
5. **Height:** a ruler from the top of the shroud to the bottom of the card's cooler (the BENCHLAB riser moved it).
   The board stack is 28 mm. Way 2 adds about 5 mm, way 1 about 6 mm.

## Two ways to mount it without drilling

Both keep the maker's back acrylic sheet on its four M3 6 mm standoffs. The sheet is what touches the case, never the
board. Both work on the place where it lies now, the top of the PSU shroud under the card. That place is flat, close to
the 12V-2x6 cable, and already proven by the measurements.

### Way 1 (recommended): 3M Dual Lock between the back sheet and the shroud

- **What:** 3M Dual Lock reclosable fastener, type 250 (SJ3550/SJ3560 family), 25 mm wide (1 inch). Four pieces about
  25 x 25 mm: one half on each corner of the back acrylic sheet, the other half on the shroud. The board lifts off
  with one pull and goes back with a click. That matters, because the PMD2X may move to the server later
  (`roadmap-updates.md` §12: "temporary move of the existing PMD2X").
- **Example listing (nothing ordered):** https://www.amazon.com/s?k=3M+Dual+Lock+SJ3560+1+inch
- **Steps:** wipe both surfaces with isopropyl alcohol. Stick the halves on the acrylic (not on the board) and on
  the shroud. Press for 30 s. Let them set before the cables pull on it (3M's usual advice is about a day; we did not
  check that against this product's sheet).
- **Works on any surface:** steel, aluminium or plastic. It does not need the hole spacing or the case name.
- **Weakness:** the 12V-2x6 cables are stiff and pull on the board. Tie them to the shroud or the case with the
  Velcro strap from the PMD2X box, so the connectors do not carry the bend.

### Way 2: countersunk pot magnets instead of the back screws (steel surface only)

- **What:** 4 countersunk neodymium pot magnets, about 16 mm across, with a countersunk hole for M3, plus 4 M3
  countersunk screws, A2 stainless. The screw goes through the magnet, then the back acrylic sheet, into the female end
  of the maker's 6 mm standoff. It replaces the maker's M3 x 5 screw, which is too short for this.
- **Screw length:** magnet height (about 4-5 mm, per the listing) + sheet thickness (step 4 above) + 3-4 mm of
  thread into the standoff. That is about 10-12 mm. Pick it after measuring. A screw too long hits the board through
  the standoff: the female thread in a 6 mm standoff is shorter than 6 mm.
- **Example listings (nothing ordered):** magnets https://www.amazon.com/s?k=countersunk+pot+magnet+16mm+M3 ;
  screws https://www.amazon.com/s?k=M3+countersunk+screw+assortment+stainless
- **Works only if** the magnet sticks to the shroud or the wall (step 3). Then the board can be put on the shroud or on
  the side wall behind the motherboard tray, and moved without tools.
- **Not checked:** that the back screws enter the female end of the standoffs (the page only says "standoff 6mm with
  thread 6mm"; he sees this when he unscrews one). Also not checked: whether the board has a magnetic (Hall) current
  sensor. Our notes say it measures through shunts (`e1-ab-pmd2x-2026-12-06.md`: «вход 12V-2x6 по шунтам»), and a
  magnet does not bias a shunt. To be safe, keep the magnets at the corners, as far from the connectors as the holes
  allow.

### Considered and dropped

- **A 2.5-inch drive tray:** a 2.5-inch drive is 100 x 70 mm, with holes on a fixed pattern. The PMD2X is 145 x
  120 mm with hole spacing that is not known. It would need an adapter plate (drilling or printing), and whether the
  case has a free tray is not known.
- **A 120 mm fan mount:** the board is 120 mm tall, but a fan's holes are 105 mm apart and take fan screws, not M3.
  Same adapter problem. It would also block a fan position.
- **Adhesive nylon snap-in PCB supports directly in the board holes** (for example
  https://www.amazon.com/s?k=adhesive+PCB+standoff+snap+in+3.2mm ): these work without drilling, but the back acrylic
  sheet must come off, the hole has to be the right size (not known), and the adhesive can only come off once. Use
  them only if the back sheet is lost.
- **The four standoffs from the server cooler's box** (feed-2026-12-23:121): they belong to the server's AM5
  mount and he is keeping them. Their thread is not known. Do not use them here.

## What must not touch the back of the board

The back of the board has the solder joints of every power connector. That includes 12 V at up to 51 A on 12V-2x6
and up to 28 A per EPS. If a joint touches the case or another joint, the PSU's protection trips or something burns.

- **No bare metal against the board's back.** The case wall, the steel shroud, a screw head, a magnet, a cable's metal
  shell, the card's backplate: all must stay off. Keep the back acrylic sheet on, at the maker's 6 mm.
- **No adhesive, foam or tape on the board itself.** Not Dual Lock, not double-sided tape, not thermal pads. The shunts
  warm up under load, and pulling the tape off can tear parts. Stick things only to the acrylic.
- **No cable pressed onto the back.** The heavy cables go around the board, not under it.
- **Keep clear:** the USB-C port (the logger reads from it) and the connectors, so cables can be plugged without
  lifting the board. The screen, if fitted, goes on the front side, on its M2.5 12 mm pillars.
- **Do not use the magnet test on the board.** Steps 3 and 5 are done on the case with the PC unplugged.

## When

He mounts it himself, after the E1 measurements. The board stays as it is until the measurement nights are done
(`work/papers/NEXT.md`, E1 items): moving it between runs changes the cable routing that the runs share. Fitting it
needs the PC off, and it is his machine (HOLD).

## Для него

После замеров E1, руками, ПК выключен: замерить линейкой расстояние между стойками PMD2X и сфоткать название корпуса;
проверить магнитом, стальной ли кожух БП; потом приклеить плату за её заднюю акриловую пластину 3M Dual Lock (на
сталь можно магнитами); голой платой к металлу не класть. Ничего не заказано.
