# SpectraStream — User Guide

**SpectraStream** (<https://spectra.adma.ai/stream/>) converts a Raman
spectrum in most vendor formats into a **NeXus** record — an open,
self-describing format suitable for sharing, archiving, and round-robin
submission. Where reference measurements are available, the wavenumber axis
(and optionally the intensity response) is calibrated before the file is
written; otherwise a valid, uncalibrated record is still produced.

> **Status: alpha.** Results are indicative. Independent verification is
> required for anything intended for publication.

No installation and no account are required; open the URL to begin.

---

## Before you start — three principles

1. **Instrument definition precedes calibration.** A calibration is valid
   for an *optical path* of an *instrument*, not for a spectrum in
   isolation. For a calibrated export, define the instrument and at least
   one optical path on the **Instruments** page before using
   **Derive calibration**.
2. **A derived calibration must be saved to be usable.** After fitting, a
   calibration remains a draft until **Save to optical path** is pressed at
   the bottom of the Derive page. Only saved calibrations are offered on the
   *Apply & export* page. The application warns while an unsaved draft is
   pending.
3. **Data is stored locally in the browser.** Instrument profiles and saved
   calibrations reside in browser storage, not on the server. Clearing site
   data removes them; use **Export profiles** for backup or migration.
   Uploaded spectra are never persisted server-side.

### Supported spectrum formats

`.spc` `.sp` `.spa` `.0` `.1` `.2` `.wdf` `.ngs` `.jdx` `.dx` `.txt` `.txtr`
`.tsv` `.csv` `.prn` `.dpt` `.rruf` `.spe` `.cha`

The same list is displayed on the Home and Apply & export pages. Format
detection is by file extension, so the extension must be present and correct.
Requests for additional formats can be raised in
[Discussions](https://github.com/h2020charisma/spectrastream/discussions).

### The instrument / optical path model

- An **instrument** is the physical device: make, model, serial number.
- An **optical path (OP)** is one configuration of that device — excitation
  wavelength, grating, slit, pinhole, and collection optics. A single
  instrument typically has several paths.
- **Excitation wavelength and calibrations are properties of the path.** A
  correction derived at 532 nm is not transferable to a 785 nm path; the
  application enforces this and will decline to apply a mismatched
  calibration.

---

## The calibrated-export workflow

### Step 1 — Instruments: define the instrument and its optical path

On the **Instruments** page, select **New instrument**. Only a name is
required; a new instrument is created with a default `OP1` optical path.

Then add or edit an optical path and record:

- **Laser wavelength (nm)** — required for NeXus export and for deriving any
  calibration; the most consequential field on the form.
- Grating (l/mm), slit size, pinhole size, collection optics, fibre diameter,
  maximum laser power, and spectral range — optional, but each improves the
  completeness of exported records.

> **Note:** changing a path's recorded wavelength triggers a warning that
> calibrations saved on that path were derived at the previous wavelength and
> should be re-derived or removed.

### Step 2 — Derive calibration

Select the instrument and optical path, then choose a protocol.

| Protocol | Reference material | Output |
| --- | --- | --- |
| **Neon + silicon (CHARISMA)** | Neon lamp (silicon and SRM optional) | Wavenumber axis, laser zero, relative intensity |
| **Silicon only** | Silicon wafer | Laser zero only |
| **SRM intensity** | Standard reference material | Relative intensity only |

Guidance for the reference inputs:

- **Declare the axis units of each slot independently.** A neon lamp recorded
  in nm alongside a silicon wafer in cm⁻¹ is expected and handled correctly.
- **Upload multiple neon exposures where available.** Exposures with
  differing integration times are HDR-merged; equal exposures are averaged.
  Neon emission lines exceed the dynamic range of a single exposure.
- **Retain the default silicon crop** (420–620 cm⁻¹ around the 520.45 cm⁻¹
  band). Peak fitting over the full range admits noise-driven candidates and
  materially degrades performance.
- The preview plot shows the spectrum the engine will actually receive —
  after merging and preprocessing, not as uploaded.
- Optional inputs are *skipped, not failed*: omitting the silicon wafer
  still yields the neon wavenumber curve.

Select **Derive calibration**. The result reports each step as applied,
skipped, or failed, together with the correction curve and diagnostics.

**Finally, scroll to "Save to optical path", provide a label, and save.**
Only then is the calibration available on *Apply & export*. Multiple
calibrations may be stored per path; the one marked **Active** on the
Instruments page is the default selection.

### Step 3 — Apply & export

1. **Upload the sample spectrum.** The page reports point count, spectral
   range, detected format, and the number of header fields read. The loaded
   spectrum is retained while the session lasts, including visits to other
   pages; uploading a new file replaces it, and removing the file (the "x"
   on the uploader) clears the page.
2. **Set the x axis units** (Raman shift cm⁻¹, absolute wavelength nm, or
   detector pixel). A data file does not declare its own axis; the choice is
   required and is not inferred.
3. **Optional preprocessing:** cropping (trim) and baseline removal, applied
   before calibration and export and recorded in the file metadata.
4. **Select the instrument profile and optical path.** This adds instrument
   metadata to the export and enables the path's saved calibrations. The
   path's laser wavelength becomes authoritative; the wavelength field locks
   to it.
5. **Choose the calibration** (the active one by default), or select "Do not
   calibrate". The chart then displays the measured and calibrated spectra
   on independent axes.
6. **Complete the measurement fields** (optional except units and
   wavelength): sample, integration time, power at sample, laser power
   percentage, temperature, and background state. These follow the
   CHARISMA/VAMAS Raman reporting template.
7. **Download:**
   - **NeXus** (`.nxs`) — the primary output, available once the laser
     wavelength is known. The page states precisely which input is missing
     until then.
   - **CSV** — always available; reflects the calibration when one is
     applied.
   - With a calibration applied, an expander offers the **calibration
     itself** as a CWA 18133:2024 §8 curve (CSV) plus metadata (JSON),
     readable without ramanchada2.

### Step 4 (recommended) — Verify

On the **Verify** page, select the calibration (the current draft or any
saved one) and check it against a material with certified line positions —
polystyrene, calcite, silicon, or a custom list (acetaminophen is provided as
a held-out generalisation check). The page reports mean peak deviation before
and after correction, a matched-peak table, CSV exports, and — with a neon
spectrum — the CWA 18133 resolution curves, including conformance with the
0.8 nm FWHM boundary.

---

## Backup and migration

On the **Instruments** page:

- **Export profiles** downloads all instruments, optical paths, and saved
  calibrations as a plain `.json` file, which can be inspected before import.
- **Import profiles** merges a file into the current library; profiles with
  a matching id are replaced.

If the browser blocks local storage (private browsing or strict privacy
settings), the Instruments page issues a warning: profiles function for the
session but are lost on tab close. Export before closing the tab.

---

## Troubleshooting

**A derived calibration does not appear on Apply & export.**
The calibration was derived but not saved. On the **Derive calibration**
page, use **Save to optical path**. The page issues a reminder until this is
done.

**A saved calibration is selected but the export is uncalibrated.**
Check for an error message above the chart. The application never silently
mis-applies a calibration:

- *Pixel axis* — calibrations cannot be applied to a detector-pixel axis
  (no established conversion exists). Re-export from the instrument software
  with a cm⁻¹ or nm axis.
- *Wavelength mismatch* — the calibration was derived at a different
  excitation wavelength than the path currently records. Re-derive it at the
  current wavelength.
- *Model failed to load* — the export falls back to uncalibrated and states
  so explicitly. Re-derive the calibration or review the recipe inputs.

**No protocol is offered for the selected wavelength.**
The shipped protocols support a fixed set of excitation lines. Verify the
wavelength recorded on the optical path; requests for additional lines can be
raised in Discussions.

**The NeXus download button is absent.**
The only mandatory inputs are the x axis units (set at the uploader) and the
laser wavelength — entered directly or taken from the selected optical path.
The page names any outstanding requirement.

**An upload is rejected.**
Format detection uses the file extension: confirm the extension is present,
correct, and among the supported formats above. Extension-less files cannot
be identified.

**The page looks empty after visiting another tab.**
A spectrum loaded in the session is retained across pages; if it is still
shown, look for the "loaded earlier in this session" note above the chart.
If the page truly is empty, the file was removed from the uploader — upload
it again.

**Instruments and calibrations have disappeared.**
These are stored in browser storage only. Restore from an **Export profiles**
backup on the Instruments page, and export after future changes.

**Large collections need processing.**
SpectraStream is intentionally a single-spectrum tool. For batch processing,
use [ramanchada2](https://github.com/h2020charisma/ramanchada2) or
[Oranchada](https://github.com/h2020charisma/oranchada) directly.

---

## Feedback

- [Report an issue](https://github.com/h2020charisma/spectrastream/issues)
- [Discussions](https://github.com/h2020charisma/spectrastream/discussions)

SpectraStream is released under the MIT licence and was funded by the
European Union's Horizon 2020 research and innovation programme under grant
agreement No. 952921 (CHARISMA).
