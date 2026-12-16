# Bill of materials: one pilot school

**Estimates for planning, not quotes.** Prices marked *checked* were read from a seller's page on
15 December 2026 and converted at the State Bank of Pakistan interbank rate of that week
(PKR 276.26 to the dollar). Some of those items were out of stock at that seller. Prices marked
*estimate* were not checked. Before buying, get two local quotes for every line.

One pilot school: about 60 pupils in Grades 5 and 6, eight reading devices shared in class
(docs/PLAN.md), one hub, no internet needed.

## 1. The school hub ($1,403, budget $1,400)

| Item | Qty | Unit | Total | Source |
| --- | ---: | ---: | ---: | --- |
| Mac mini, M6 chip, 24 GB memory, 512 GB SSD | 1 | $1,299 | $1,299 | *checked*: US list price ([iClarified price tracker](https://www.iclarified.com/p1306/mac-mini-m6-24gb-ram-512gb-ssd)); Pakistan import price will differ |
| External SSD, 1 TB, USB-C, for the nightly local backup | 1 | $80 | $80 | *estimate* |
| USB sticks, 64 GB (two for the weekly backup swap, one for updates and district sync) | 3 | $8 | $24 | *estimate* |

Why this hub: 24 GB of memory runs Masha'l's main AI model, Gemma 4 12B, quantised to 4 bits
(roughly 8 GB with its working memory, *estimate*), next to the school website, with room for the
optional MADLAD-400 translator (about 3 GB) and to spare (docs/AI.md). It draws little power, is quiet in a classroom
and runs for years. `ops/install.sh` sets it never to sleep and to start
again by itself after a power cut. Nothing in Masha'l needs a Mac: the same install works on a
Linux mini-PC, and a school can swap the hub if prices or supply change.

## 2. Network and power ($359, budget $500)

| Item | Qty | Unit | Total | Source |
| --- | ---: | ---: | ---: | --- |
| Wi-Fi 6 ceiling access point (example: TP-Link EAP610) | 1 | $97 | $97 | *checked*: PKR 26,700, in stock ([w11stop](https://w11stop.com/security-cables/tp-link-eap610-ax1800-ceiling-mount-wifi-6-access-point-price-in-pakistan)) |
| PoE injector for the access point, if not in the box | 1 | $15 | $15 | *estimate* |
| Small router (hands out addresses, keeps the hub's address fixed) | 1 | $30 | $30 | *estimate* |
| UPS, 1100 VA (example: APC BX1100LI) | 1 | $87 | $87 | *checked*: PKR 23,999, out of stock at that seller ([mega.pk](https://www.mega.pk/ups_products/17576/APC-BX1100LI-MS-1100VA-230V-AVR-Power-Backup-UPS-IEC-and-Universal-Sockets.html)) |
| Lockable steel cabinet with air holes, wall-mounted | 1 | $100 | $100 | *estimate* |
| Surge-protected power strip, Ethernet cables, cable ties, labels | 1 | $30 | $30 | *estimate* |

The access point covers one or two classrooms. A school spread over several buildings needs a
second one (about $97 more). The UPS keeps the hub, router and access point running through
short power cuts, and lets the hub shut down cleanly in long ones; test the real runtime on site.
Solar panels are outside this budget and are requested in kind (docs/PLAN.md).

## 3. Reading devices ($1,691, budget $1,280: $411 over)

| Item | Qty | Unit | Total | Source |
| --- | ---: | ---: | ---: | --- |
| Android tablet, 11 inch, 4 GB / 64 GB, Wi-Fi (example: Samsung Galaxy Tab A9+ X210) | 8 | $186 | $1,491 | *checked*: PKR 51,499, out of stock at that seller ([mega.pk](https://www.mega.pk/multimediatablets_products/24778/Samsung-Galaxy-Tab-A9-Plus-X210-4GB-RAM-64GB-Storage-Wifi.html)) |
| Child-size wired headset with microphone (wired: no pairing, no charging) | 10 | $12 | $120 | *estimate*: 8 plus 2 spares |
| Rugged case with stand | 8 | $10 | $80 | *estimate* |

**This line is over the year-one budget.** The device type is still open: Android tablet or
e-paper reader with a headset, after sample tests in early 2027 (docs/PLAN.md). Ways to close the
gap, in order of preference: a cheaper 8 to 10 inch Android tablet with at least 3 GB of memory
and a current Chrome (about $120 would fit); buying the 24 devices for three schools in one
order; or six devices per school with a rota. Any device works if its browser supports service
workers over HTTPS and it can install the hub's certificate (docs/operations/HTTPS.md).

## Total for one school

| Part | Estimate | Year-one budget |
| --- | ---: | ---: |
| School hub | $1,403 | $1,400 |
| Network and power | $359 | $500 |
| Reading devices | $1,691 | $1,280 |
| **Total** | **$3,453** | **$3,180** |

Every single item is far under the fellowship's limit of $5,000 per hardware item.

## The district hub

The same Mac mini, external SSD and three USB sticks ($1,403), plus a UPS ($87): about
$1,490. It holds the update signing key and receives the schools' signed class totals
(docs/operations/DISTRICT_SYNC.md). Keep it in the district office, not in a school.

## Spares for the pilot (all three schools)

Two headsets per school are in the list above. Add one spare tablet and one spare USB stick for
the three schools together (about $195), kept at the district office.
