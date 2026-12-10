# Infinix X678B: Custom Boot Logo & Fastboot Screen (`xd`)

Flashable MTK `logo` partition for the **Infinix NOTE 30 Pro / X678B**
(MediaTek MT6789 / Helio G99, A/B device).

Replaces:
- **Boot logo** (entries 0, 38) → `xd` design
- **Fastboot Mode screen** (entry 60) → `xd` design

All other 59 entries (charging bars, Super Charge frames, kernel anim frames,
etc.) are copied byte-for-byte from stock.

> **DWYOR (Do What You Own, Risk).** You root/unlock your own device. A bad
> `logo` image can leave the boot screen blank; you hold the stock backup and
> you know how to flash it back. Proceed accordingly.

---

## Previews

| Boot logo (`xd`) | Fastboot screen (`xd`) |
|---|---|
| ![boot](previews/boot_logo_xd.png) | ![fastboot](previews/fastboot_screen_xd.png) |

`previews/fastboot_screen_xd.png` is the true on-screen (RGB) colours. The file
actually written to the partition stores pixels in MTK's BGRA byte order, so a
raw dump of entry 60 will look colour-inverted until you swap R↔B back.

---

## Repo layout

```
flash/logo_fastboot_xd.bin   # final 24 MiB zero-padded image. Flash this.
scripts/mtk_logo.py          # MTK LOGO container tool (info/extract/repack/selftest)
previews/boot_logo_xd.png    # preview: boot screen (RGB)
previews/fastboot_screen_xd.png  # preview: fastboot screen (RGB)
README.md                    # this file
```

> **Wherever you put the file, it works.** The commands below use `$IMG` to mean
> "the full path to `logo_fastboot_xd.bin` on your PC". Whether you clone the
> repo, download the release asset, or drop it in any folder, just set `IMG`
> to that path first.
>
> ```bash
> # example: you downloaded it into Downloads/
> IMG="$HOME/Downloads/logo_fastboot_xd.bin"
> # example: you cloned the repo and are in its root
> IMG="./flash/logo_fastboot_xd.bin"
> ```

- `flash/logo_fastboot_xd.bin`
  - md5: `68621f03016b6de143b98a1245c21844`
  - size: 25,165,824 bytes (24 MiB)
  - entries: 61
  - modified: 0, 38, 60
  - unchanged: everything else

---

## Prerequisites

- **ADB** installed on your PC
- Either:
  - **Root** (KernelSU / Magisk / ReSukiSU), where `adb shell su -c 'id'` returns `uid=0`
  - **or** an **unlocked bootloader** for the `fastboot flash` path
- Device connected and trusted (USB debugging authorised)

---

## Step 0: Back up the stock partition (MUST DO FIRST)

```bash
# Confirm root
adb shell su -c 'id'

# Active slot (A/B device; you write both regardless)
adb shell getprop ro.boot.slot_suffix

# Backup both slots to /sdcard
adb shell su -c 'dd if=/dev/block/by-name/logo_a of=/sdcard/logo_a_stock.bin bs=4096'
adb shell su -c 'dd if=/dev/block/by-name/logo_b of=/sdcard/logo_b_stock.bin bs=4096'

# Pull to PC
adb pull /sdcard/logo_a_stock.bin
adb pull /sdcard/logo_b_stock.bin

# Verify (25165824 bytes each)
ls -l logo_a_stock.bin logo_b_stock.bin
```

> **Save these two files somewhere safe.** They are your only rollback path.

---

## Flash: Method A (root + `dd`, works with or without an unlocked bootloader)

```bash
# 1. Push image to device (from wherever you saved it)
adb push "$IMG" /sdcard/logo_fastboot_xd.bin

# 2. Write both slots
adb shell su -c 'dd if=/sdcard/logo_fastboot_xd.bin of=/dev/block/by-name/logo_a bs=4096 conv=fsync'
adb shell su -c 'dd if=/sdcard/logo_fastboot_xd.bin of=/dev/block/by-name/logo_b bs=4096 conv=fsync'

# 3. Read back + verify MD5
adb shell su -c 'dd if=/dev/block/by-name/logo_a of=/sdcard/verify_a.bin bs=4096'
adb shell su -c 'dd if=/dev/block/by-name/logo_b of=/sdcard/verify_b.bin bs=4096'
adb pull /sdcard/verify_a.bin
adb pull /sdcard/verify_b.bin
md5sum "$IMG" verify_a.bin verify_b.bin
# all three must equal 68621f03016b6de143b98a1245c21844
```

## Flash: Method B (`fastboot flash`, unlocked bootloader only)

Since this device runs an **unlocked** bootloader, you can also flash from the
PC without ADB/root, directly to the partition:

```bash
# 1. Reboot into bootloader
adb reboot bootloader

# 2. Flash both slots (A/B). fastboot runs on your PC, use the $IMG path.
fastboot flash logo_a "$IMG"
fastboot flash logo_b "$IMG"
# some MTK builds expose the bare name instead:
#   fastboot flash logo "$IMG"

# 3. Reboot
fastboot reboot
```

> On A/B devices flash **both** `logo_a` and `logo_b` (or use the bare
> `logo` target if your `fastboot` maps it to both). If a slot name isn't
> accepted, run `fastboot flash --help` / `fastboot partitions` to list the
> exact names on your build.

---

## Test

```bash
# Normal boot. `xd` boot logo
adb reboot

# Fastboot. `xd` Fastboot Mode screen
adb reboot bootloader
```

---

## Restore stock (rollback)

```bash
# Method A (root + dd)
adb push logo_a_stock.bin /sdcard/logo_a_stock.bin
adb shell su -c 'dd if=/sdcard/logo_a_stock.bin of=/dev/block/by-name/logo_a bs=4096 conv=fsync'
adb shell su -c 'dd if=/sdcard/logo_a_stock.bin of=/dev/block/by-name/logo_b bs=4096 conv=fsync'
adb reboot

# Method B (fastboot, unlocked bootloader)
adb reboot bootloader
fastboot flash logo_a logo_a_stock.bin
fastboot flash logo_b logo_b_stock.bin
fastboot reboot
```

---

## Modifying the image manually (swap a screen)

```bash
# 1. Extract all 61 entries (run from wherever mtk_logo.py is; here the repo root)
python scripts/mtk_logo.py extract "$IMG" out/

# 2. Prepare a 1080x2400 RGBA PNG with R and B swapped (BGRA for MTK LK)
# 3. Repack
python scripts/mtk_logo.py repack "$IMG" new.bin "60=my_fastboot.png"

# 4. Sanity-check the round trip
python scripts/mtk_logo.py selftest new.bin

# 5. Flash new.bin via Method A or B (set IMG to new.bin's path)
```

> **Windows note:** `md5sum` is a Unix tool. On Windows use `certutil -hashfile
> <file> MD5` (or PowerShell `Get-FileHash <file> -Algorithm MD5`). The `adb` /
> `fastboot` commands are the same on Windows; only the `md5sum` step changes.

### BGRA channel swap (Python)

```python
from PIL import Image
im = Image.open("my_design.png").convert("RGBA")
r, g, b, a = im.split()
Image.merge("RGBA", (b, g, r, a)).save("my_design_bgra.png")
```

---

## Container format (MTK LOGO)

| Offset | Field |
|---|---|
| `0x000` | u32 magic `0x58881688` |
| `0x004` | u32 payload_size (measured from `0x200`) |
| `0x008` | sig `"LOGO"` |
| `0x200` | u32 entry_count (= 61) |
| `0x204` | u32 payload_size (duplicate) |
| `0x208` | u32 offsets[61], relative to `0x200` |
| `0x2FC` | first zlib-compressed RGBA pixel stream |

Each entry is a zlib-compressed raw RGBA (4 bytes/pixel) blob. MTK LK reads
pixels in **BGRA** byte order, so custom images must have R↔B swapped before
repacking or colours appear inverted (blue → tan/orange).

---

## Entry map

| Entry | Content |
|---|---|
| 0, 38 | Boot logo (identical pair). **Modified** |
| 1 | Battery 100% |
| 2, 39, 41 | Charging icons |
| 3 | "Error! Please plug out charger!" |
| 4–24, 49–59 | Progress strips (8×315/336/360/28) |
| 25–35 | Kernel animation frames |
| 42–48 | "Super Charge" frames |
| **60** | **Fastboot Mode screen**. **Modified** |

---

## Caveats

- **Both slots** must be written. A/B failover restores the old image from the
  slot you didn't update.
- **Keep your stock backup.** It is the only recovery path.
- **BGRA byte order**: MTK LK reads pixels as B, G, R, A.
- Works on the stock ROM; verify the `logo` partition still has 61 entries
  after any OTA before flashing a new build.
- **DWYOR.**
