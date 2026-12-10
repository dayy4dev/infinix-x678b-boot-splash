# Infinix X678B — Custom Boot Logo & Fastboot Screen (`xd`)

Flashable MTK `logo` partition for the **Infinix NOTE 30 Pro / X678B**
(MT6789, Android 16, A/B device).

Replaces:
- **Boot logo** (entries 0, 38) → `xd` blue design
- **Fastboot Mode screen** (entry 60) → `xd` blue design

All other 59 entries (charging bars, Super Charge frames, etc.) are
copied byte-for-byte from stock.

---

## Repo layout

```
flash/logo_fastboot_xd.bin    # final 24 MiB zero-padded image — flash this
scripts/mtk_logo.py          # MTK LOGO container tool (info/extract/repack/selftest)
previews/boot_logo_xd.png    # preview: boot screen
previews/fastboot_screen_xd.md5  # 68621f03016b6de143b98a1245c21844
size: 25,165,824 bytes (24 MiB)
entries: 61
entries modified: 0, 38, 60
entries unchanged: 1–59 (all others)
```

---

## Prerequisites

- **Root access** (KernelSU / Magisk / ReSukiSU — `su` must work via `adb shell su -c 'id'`)
- **ADB** installed on your PC
- Device booted into Android (`adb shell getprop sys.boot_completed` → `1`)
- **Do NOT flash via `fastboot flash logo`** — bootloader is locked on this device

---

## Step 0 — Back up the stock partition (MUST DO FIRST)

```bash
# Verify root
adb shell su -c 'id'
# Expected: uid=0(root)

# Detect active slot
adb shell getprop ro.boot.slot_suffix
# Returns _a or _b (device is A/B; you write both regardless)

# Backup both slots
adb shell su -c 'dd if=/dev/block/by-name/logo_a of=/sdcard/logo_a_stock.bin bs=4096'
adb shell su -c 'dd if=/dev/block/by-name/logo_b of=/sdcard/logo_b_stock.bin bs=4096'

# Pull to PC
adb pull /sdcard/logo_a_stock.bin
adb pull /sdcard/logo_b_stock.bin

# Verify size (should be 25165824 bytes each)
ls -l logo_a_stock.bin logo_b_stock.bin
```

> **Save these two files somewhere safe.** They are your only rollback path.
> If the custom image ever fails, flash these back to restore stock.

---

## Flash the custom image

```bash
# 1. Push the image to the device
adb push flash/logo_fastboot_xd.bin /sdcard/logo_fastboot_xd.bin

# 2. Write to both slots (A and B)
adb shell su -c 'dd if=/sdcard/logo_fastboot_xd.bin of=/dev/block/by-name/logo_a bs=4096 conv=fsync'
adb shell su -c 'dd if=/sdcard/logo_fastboot_xd.bin of=/dev/block/by-name/logo_b bs=4096 conv=fsync'

# 3. Read back both slots for verification
adb shell su -c 'dd if=/dev/block/by-name/logo_a of=/sdcard/verify_a.bin bs=4096'
adb shell su -c 'dd if=/dev/block/by-name/logo_b of=/sdcard/verify_b.bin bs=4096'

# 4. Pull and compare MD5
adb pull /sdcard/verify_a.bin
adb pull /sdcard/verify_b.bin
md5sum flash/logo_fastboot_xd.bin verify_a.bin verify_b.bin
# All three must show: 68621f03016b6de143b98a1245c21844
```

---

## Test

```bash
# Normal boot — you should see the `xd` blue boot logo
adb reboot

# Fastboot mode — you should see the `xd` blue Fastboot Mode screen
adb reboot bootloader
```

---

## Restore stock (rollback)

```bash
# Push your stock backup from Step 0
adb push logo_a_stock.bin /sdcard/logo_a_stock.bin
adb shell su -c 'dd if=/sdcard/logo_a_stock.bin of=/dev/block/by-name/logo_a bs=4096 conv=fsync'
adb shell su -c 'dd if=/sdcard/logo_a_stock.bin of=/dev/block/by-name/logo_b bs=4096 conv=fsync'
adb reboot
```

---

## Can you flash via `fastboot flash` instead?

**Short answer: No, not on this device.**

The bootloader is **locked** (`fastboot getvar unlocked` → `no`).
The command `fastboot flash logo logo_fastboot_xd.bin` will fail with:

```
FAILED (remote: 'unlock_ability: false')
```

This is a hardware-level restriction on MTK devices with locked bootloaders.
The only write path is **root + `dd`** as shown above.

### If you want to use `fastboot flash` (requires bootloader unlock)

1. Unlock the bootloader (data wipe, voids some warranty, may trigger
   "UNLOCKED" indicator on Fastboot Mode screen).
2. Reboot to bootloader: `adb reboot bootloader`
3. Flash:
   ```bash
   fastboot flash logo logo_fastboot_xd.bin
   fastboot flash logo_b logo_fastboot_xd.bin   # for A/B, flash both
   fastboot reboot
   ```

> **Warning:** Unlocking the bootloader on MTK devices is often
> **permanent** (cannot re-lock on many Infinix models). The device will
> also show "BOOTLOADER: UNLOCKED" on the fastboot screen. If that matters
> to you, stick with the root + `dd` method above.

---

## Modifying the image manually (repack entries)

If you want to change a specific screen (e.g. replace the fastboot design),
use `mtk_logo.py`:

```bash
# 1. Extract all 61 entries from the current image
python scripts/mtk_logo.py extract flash/logo_fastboot_xd.bin out/

# 2. Prepare your replacement PNG (1080x2400 RGBA, R/B channels swapped for BGRA)
#    The MTK LK reads pixels as BGRA — your PNG must have R↔B swapped
#    before repacking, or colours will appear inverted (blue → tan/orange).

# 3. Repack with your replacement
python scripts/mtk_logo.py repack flash/logo_fastboot_xd.bin new_image.bin "60=my_new_fastboot.png"

# 4. Verify selftest
python scripts/mtk_logo.py selftest new_image.bin

# 5. Flash new_image.bin using the same dd commands as above
```

### BGRA channel swap (Python snippet)

```python
from PIL import Image
im = Image.open("my_design.png").convert("RGBA")
r, g, b, a = im.split()
swapped = Image.merge("RGBA", (b, g, r, a))
swapped.save("my_design_bgra.png")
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
| `0x208` | u32 offsets[61] — relative to `0x200` |
| `0x2FC` | first zlib-compressed RGBA pixel stream |

Each entry: zlib-compressed raw RGBA (4 bytes/pixel).
Partition: 25,165,824 bytes (24 MiB) per slot.

---

## Entry map

| Entry | Content |
|---|---|
| 0, 38 | Boot logo (identical pair) — **modified** |
| 1 | Battery 100% |
| 2, 39, 41 | Charging icons |
| 3 | "Error! Please plug out charger!" |
| 4–24, 49–59 | Progress strips (8×315/336/360/28) |
| 25–35 | Kernel animation frames |
| 42–48 | "Super Charge" frames |
| **60** | **Fastboot Mode screen** — **modified** |

---

## Caveats

- **Both slots** must be written. A/B failover will restore the old image
  from the slot you didn't update.
- **Never delete your stock backup** (`logo_a_stock.bin` / `logo_b_stock.bin`).
- **BGRA byte order**: MTK LK interprets pixel bytes as B, G, R, A.
  If you build a custom image, swap R↔B before repacking.
- **Locked bootloader**: `fastboot flash` is refused. Use root + `dd`.
