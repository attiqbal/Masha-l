# Setting up one school

A checklist for the district team, from a site visit to handing over. It needs no internet at
the school. Plan two days on site, with the school's two local operators there from the start:
they will look after the hub afterwards (docs/operations/OPERATOR_GUIDE.md).

Parts: [BILL_OF_MATERIALS.md](BILL_OF_MATERIALS.md).

## Before the visit (at the district office)

1. **Site visit, a week earlier.** Agree with the head teacher where the cabinet goes: a room
   that locks, away from water and direct sun, near a socket, central to the classrooms that
   will use the devices. Note when the power usually goes off.
2. **Make the install kit** on the district hub: `ops/make-kit.sh` writes the software, its
   Python and the fonts to a USB stick. Copy the district's update key (`keys/*.pub`) onto it.
3. **Name the hub** after the school, short and plain: `khyber-ps-07`. Write the name, the Wi-Fi
   name and the Wi-Fi password on a card that stays with the district.
4. **Charge and update the tablets** at the office (system updates and Chrome), switch off
   their app stores and accounts, and number them 1 to 8 with a label.
5. Print the forms the school needs: guardian consent (pupils, reading recordings, elders'
   stories), the class list template, and the operator guide.

## Day one: hub and network

1. **Cabinet and power.** Mount the cabinet. UPS inside, plugged into the wall through the
   surge strip; hub, router and access point plugged into the UPS's battery sockets.
2. **Network.** Hub to router by Ethernet. Access point on the ceiling or high on a wall,
   powered by PoE, cabled to the router. Set the Wi-Fi name and password, turn off the
   router's internet port if there is no internet, and give the hub a fixed address
   (DHCP reservation), for example `192.168.4.10`.
3. **Install.** Borrow a screen and keyboard for the Mac mini (or use the district laptop
   over the network). Set the computer name to the hub name. Then:
   `sudo /Volumes/<stick>/ops/install.sh --kit /Volumes/<stick>/kit --https`.
   It sets the hub never to sleep and to start again after a power cut, and starts the
   school website at boot.
4. **Certificate.** `mashal-ops tls show`. Write the fingerprint on a label on the hub and in
   the district's card.
5. **School and staff.** `mashal school add "<school name>" --district "<district>"`, then
   one `mashal teacher add` per teacher, with `--head` for the head teacher, and
   `mashal teacher pin` for each, typed by the teacher themselves.
6. **Check.** Open `http://<hub name>:8000/ops/health` on a tablet. Every line should say OK,
   except "USB backup" and "Restore test", which come right at the end of day two.
7. **Power-cut test.** Pull the UPS's wall plug for five minutes, then the hub's own plug for
   a moment. The hub should come back by itself and the health page should say OK.

## Day two: classes, devices and handing over

1. **Classes and pupils.** The head teacher signs in, adds the classes, and pastes the class
   lists (or `mashal pupils import`). Record consent from the signed forms, one form per pupil, before any
   pupil uses a device.
2. **Tablets.** On each tablet open `http://<hub name>:8000/ops/enrol`, check the fingerprint
   against the hub's label, install the certificate, open `https://<hub name>.local:8443/` and
   add it to the home screen (docs/operations/HTTPS.md). Then switch the Wi-Fi off for a minute
   and check that a story already opened still reads.
3. **Headsets.** Plug each one in, play an audio story, and check the volume is safe for children.
4. **First backup with the operators.** `sudo mashal-ops backup` to stick 1, then
   `sudo mashal-ops restore-test`. The operators do the second backup themselves, to stick 2.
5. **Sync key.** `mashal-ops sync key`. Read the short check code to the district by phone
   and write it in the district's card; the district registers the hub with the first file.
6. **Hand over.** Walk the operators through the morning check, the Friday backup and who to
   call. Leave a printed operator guide in the cabinet. Stick 2 goes home with
   the head teacher or an operator, never stays in the cabinet.

## Handing-over checklist

| Check | Done |
| --- | --- |
| Health page all OK, including USB backup and restore test | |
| Hub starts again by itself after a power cut | |
| All tablets open the HTTPS address, and a story reads with the Wi-Fi off | |
| Fingerprint and sync check code written on the district's card | |
| Every teacher can sign in with their own PIN | |
| Consent recorded for every pupil on the class lists | |
| Both operators did a backup themselves | |
| Cabinet locked; key with the head teacher, spare key at the district | |
| AI left off (it switches on only after its release test; docs/AI.md) | |

## After the visit

- The district calls in the first week and checks that the Friday backup was done.
- Software updates come as signed files on a USB stick (docs/operations/UPDATES.md).
- Each term the school sends its class totals on a stick (docs/operations/DISTRICT_SYNC.md);
  the district sees them on `/ops/district`.
