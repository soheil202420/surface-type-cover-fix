# Surface Type Cover Fix — keyboard not detected / only types when held down

> **Read this as a web page:** **[surface.soheil.best](https://surface.soheil.best/)** ·
> **[راهنمای فارسی](https://surface.soheil.best/fa/)** — same content, no GitHub account needed.

A small PowerShell script that repairs a **Surface Type Cover** (or Surface Pro Keyboard)
that stopped working after a Windows 11 update. It fixes the two faults that actually cause
this, in the order worth trying.

**Works for:** Surface Pro 8, Pro 9, Pro 7+, Surface Laptop Studio, Surface Laptop 4/5,
Surface Go 3/4, and other Surface models whose cover connects through the Surface Serial Hub.

---

## فارسی (Persian) — خلاصه

اگر بعد از آپدیت ویندوز، **کیبورد سرفیس (Type Cover) کار نمی‌کند**، یا **تاچ‌پد کار می‌کند
ولی تایپ نمی‌کند**، یا **هر کلید را باید چند ثانیه نگه دارید تا بنویسد**، این اسکریپت مشکل را
حل می‌کند. نیازی به نصب مجدد ویندوز نیست.

### راه سریع

1. روی `Code` سبز رنگ بزنید → **Download ZIP**
2. فایل را از حالت فشرده خارج کنید
3. روی **`Run-Repair.bat`** دوبار کلیک کنید
4. در پنجره‌ای که باز می‌شود **Yes** بزنید

اسکریپت خودش مشکل را پیدا می‌کند و ترمیم می‌کند. حدود یک دقیقه طول می‌کشد و در این مدت
کیبورد و تاچ‌پد ممکن است کار نکنند.

**دلیل اصلی که تقریباً همه دنبالش می‌گردند:** در بیشتر موارد سخت‌افزار سالم است. ویندوز
قابلیت **FilterKeys (SlowKeys)** را روشن کرده که یعنی هر کلید باید حدود یک ثانیه نگه داشته
شود تا قبول شود. نتیجه‌اش این است که کیبورد «کار نمی‌کند» در حالی که تاچ‌پد سالم است.
این اسکریپت این تنظیم را خاموش می‌کند.

**علت دوم:** درایور `Surface Serial Hub` با خطای **Code 10** بالا نمی‌آید. این یک دستگاه
مسئول کل کاور است؛ وقتی خراب می‌شود کیبورد، تاچ‌پد، قلم، اثر انگشت و باتری همه با هم غیب
می‌شوند. اسکریپت با سوییچ `-RebuildDriverStack` کل زنجیره را از نو می‌سازد.

مستندات کامل انگلیسی پایین‌تر است.

---

## Which of the two faults do you have?

Open Device Manager (`Win+X` → Device Manager) and look at **System devices**:

| What you see | Fault | Fix |
|---|---|---|
| No yellow marks. Everything looks fine. But typing does nothing — holding a key for a second works. | **FilterKeys / SlowKeys** | Default script run |
| `Surface Serial Hub Driver` has a yellow `!` and says *This device cannot start. (Code 10)* | **Hub driver stack** | `-RebuildDriverStack` |
| No keyboard, no touchpad, and no battery icon | **Hub driver stack** | `-RebuildDriverStack` |

Both faults can be present at the same time, which is why the default repair does the
accessibility check first and the driver rebuild is one flag away.

> **Why holding the key matters.** If holding a key for a second makes it register, the
> keyboard hardware is fine and no driver work will ever help — it is FilterKeys. This single
> question saves hours and is the most common miss.

---

## Quick start

```powershell
# 1. download the repo (or use the green Code button -> Download ZIP)
git clone https://github.com/soheil202420/surface-type-cover-fix.git
cd surface-type-cover-fix

# 2. see what would change, without changing anything
powershell -NoProfile -ExecutionPolicy Bypass -File .\Fix-SurfaceTypeCover.ps1 -DryRun

# 3. run the repair
powershell -NoProfile -ExecutionPolicy Bypass -File .\Fix-SurfaceTypeCover.ps1

# 4. if the Surface Serial Hub is still failing, rebuild the driver stack (needs admin)
powershell -NoProfile -ExecutionPolicy Bypass -File .\Fix-SurfaceTypeCover.ps1 -RebuildDriverStack
```

Or just double-click **`Run-Repair.bat`**, which asks for administrator rights and runs the
full repair for you.

---

## What the script actually does

### Fault 1 — FilterKeys / SlowKeys (no admin needed)

Windows has an accessibility feature that requires a key to be held for a set time before it
is accepted. When enabled with a delay of 1000 ms, every keystroke you type quickly is thrown
away. It looks exactly like broken hardware, it survives driver reinstalls, and it is invisible
unless you know to look for it.

The script reads the **live** setting through `SystemParametersInfo` (the registry value alone
is not enough — the running input stack keeps the old value until you log off), turns
FilterKeys, StickyKeys and ToggleKeys off, then writes the registry so the change survives a
reboot.

```
BEFORE: flags=127   FILTERKEYSON=True    SLOWKEYS_DELAY=1500 ms
AFTER : flags=2     FILTERKEYSON=False   SLOWKEYS_DELAY=0 ms
```

### Fault 2 — Surface Serial Hub driver stack (admin required)

The Type Cover is **not** a USB device. The path is:

```
Intel Serial IO GPIO (ACPI\INT34C5)
  └─ Intel Power Engine Plugin (ACPI\INT33A1)
       └─ Intel Serial IO UART (PCI\VEN_8086&DEV_A0A8)
            └─ Surface ACPI Platform Extension (ACPI\MSHW0299)
                 └─ Surface Serial Hub (ACPI\MSHW0084)
                      └─ Type Cover keyboard / touchpad / pen / fingerprint / battery
```

`ACPI\MSHW0084` is the single device that owns the whole cover. When it fails to start with
Code 10, every child node disappears with it — that is why the keyboard, the touchpad and the
battery icon vanish together.

Restarting the device, disabling it, reinstalling the driver, and running DISM/SFC all fail on
this fault. What works is removing **every device in the chain together with its vendor driver
packages**, then reinstalling the two Surface packages so Windows rebuilds the stack from
scratch. The script does exactly that, with a registry backup first:

1. records each device's bound `oemNN.inf` and exports the `Enum` keys to a backup folder
2. removes the devices child-first
3. deletes the **vendor** driver packages (`oemNN.inf` only — built-in Windows drivers such as
   `intelpep.inf` are left alone, Windows rebinds them on rescan)
4. clears the stale `Enum\ACPI\MSHW0084`, `MSHW0299`, `INT33A1` keys
5. rescans, then reinstalls `SurfaceAcpiPlatformExtensionDriver.inf` and
   `SurfaceSerialHubDriver.inf`

Observed result on the machine this was developed on (Surface Pro 8, 24H2 → 25H2):

```
BEFORE: hub Error / CM_PROB_FAILED_START   cover nodes 0/25   keyboards 2   touchpads 0
AFTER : hub OK    / CM_PROB_NONE           cover nodes 25/25  keyboards 4   touchpads 1
```

**Requires** the official Surface driver and firmware package to be installed (it supplies the
two INF files). If it is missing, the script tells you where to get it:
<https://www.microsoft.com/surface-support>

---

## Safe to run?

- No firmware, UEFI or Secure Boot change. Nothing that can trigger BitLocker recovery.
  (Still, note your BitLocker recovery key before any driver work — `manage-bde -protectors -get C:`)
- Registry keys are exported to `%USERPROFILE%\SurfaceTypeCoverFix\backup-<timestamp>\` first.
- Only devices in the cover chain are touched. No other hardware is affected.
- `-DryRun` prints every action without performing it.
- A log is written to `%USERPROFILE%\SurfaceTypeCoverFix.log`.

---

## Parameters

| Parameter | Meaning |
|---|---|
| *(none)* | Fix accessibility keyboard settings, report on the hub. No admin needed. |
| `-RebuildDriverStack` | Also rebuild the cover driver chain. Needs admin; the script self-elevates. |
| `-SkipFilterKeys` | Leave accessibility settings alone. |
| `-DryRun` | Show every planned action, change nothing. |
| `-NoPause` | Do not wait for a keypress at the end (for unattended use). |

---

## Search terms this page answers

Surface Type Cover not working · Surface keyboard not detected · Surface Pro keyboard stopped
working after Windows update · Surface keyboard types only when holding keys · touchpad works
but keyboard does not · Surface Serial Hub Driver Code 10 · CM_PROB_FAILED_START MSHW0084 ·
Surface battery icon missing · Windows 11 25H2 Surface keyboard broken · FilterKeys SlowKeys
keyboard broken · کیبورد سرفیس کار نمی‌کند · کیبورد تایپ کاور سرفیس · تاچ پد کار می‌کند تایپ
نمی‌کند · سرفیس پرو ۸ کیبورد · درایور Surface Serial Hub خطای 10 · بعد از آپدیت ویندوز کیبورد
سرفیس · کیبورد سرفیس باید نگه دارم تا تایپ شود

---

## If it still does not work

1. Run `Fix-SurfaceTypeCover.ps1 -RebuildDriverStack` once more and **restart Windows** with
   the cover detached. Reattach the cover only after Windows has fully started.
2. Install the official Surface driver and firmware package for your exact model, restart, and
   run the script again.
3. **Test the cover outside Windows.** Shut down fully, hold **Volume Up**, tap **Power**, keep
   holding Volume Up until the UEFI screen appears, then try the cover's arrow keys there.
   If the cover does not work in UEFI either, the hardware is at fault — contact Surface
   support. No software fix will help, and the script cannot detect this for you.

---

## Contributing

Different Surface models expose the same chain under the same ACPI IDs, so the script is
model-independent. If it worked for you on a model not listed at the top, or if a step needed a
change, open an issue with:

- your model and Windows build (`winver`)
- the `%USERPROFILE%\SurfaceTypeCoverFix.log` file
- what Device Manager showed before the repair

## License

MIT — see [LICENSE](LICENSE). Use at your own risk; read the script before running it.
