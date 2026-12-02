"""Apply a calibration to a spectrum and export it.

This is where a derived calibration gets *used*: pick the instrument and
optical path, choose one of its saved calibrations, and it is applied to the
uploaded spectrum before export. Deriving one happens on the other page.


Two things are required and everything else is optional. The axis units and the
excitation wavelength are not metadata *about* the data -- they are what makes
the numbers mean anything, and a record missing them cannot be compared with
anything else. No profile, no calibration and no other field is needed.

Optional fields follow the CHARISMA/VAMAS Raman reporting template, so a
spectrum described here carries the same facts as one described for a
round-robin.
"""

from pathlib import Path

import pandas as pd
import streamlit as st
from ramanchada2.io.output.write_csv import write_csv as io_write_csv

from spectrastream.acquisition import (
    BACKGROUND_CHOICES,
    UNIT_LABELS,
    Acquisition,
    guess_from_metadata,
)
from spectrastream.calibration import CalibrationError, get_engine
from spectrastream.cwa import (
    CwaExportError,
    cm1_bounds,
    export_x_files,
    x_calibration_model,
)
from spectrastream.ingest import SUPPORTED_FORMATS, IngestError, load_spectrum
from spectrastream.nexus import missing_minimum, nexus_filename, spectrum_to_nexus
from spectrastream.preprocess import (
    BASELINE_METHODS,
    PreprocessError,
    PreprocessStep,
    apply_steps,
)
from spectrastream.upload import files_changed
from ui.charts import show_spectrum, show_twin, x_title
from ui.state import get_state

state = get_state()

_FORMATS = ", ".join(f".{f}" for f in SUPPORTED_FORMATS)

_UPLOAD_KEY = "target_file"


def _on_upload_change() -> None:
    """Record a user-initiated removal of the file.

    Streamlit resets the uploader when the user navigates away and back, and
    a reset looks exactly like a removal by value alone. The callback runs on
    user interaction only, so this flag is what tells the two apart: a real
    removal must clear the spectrum, a page switch must not.
    """
    session = get_state()
    if not st.session_state[_UPLOAD_KEY]:
        session.uploaded_cleared = True


upload_row = st.columns([2, 1])
uploaded = upload_row[0].file_uploader(
    "Spectrum file",
    accept_multiple_files=False,
    key=_UPLOAD_KEY,
    on_change=_on_upload_change,
    help=f"Any format ramanchada2 can read: {_FORMATS}.",
)

# Asked here, not further down: nothing in a bare data file says whether its x
# axis is Raman shift, wavelength or detector pixels, and guessing would mean
# plotting and exporting it under the wrong label.
unit_options = list(UNIT_LABELS)
state.acquisition.units = upload_row[1].selectbox(
    "X axis units",
    options=unit_options,
    index=unit_options.index(state.acquisition.units)
    if state.acquisition.units in unit_options
    else 0,
    format_func=lambda u: UNIT_LABELS[u],
    help="What the numbers on the x axis actually are.",
)

if uploaded is None:
    # Blank means one of two things: the user removed the file (which fires
    # the callback above), or they navigated away and Streamlit reset the
    # widget. Only the first asks us to forget the spectrum -- discarding it
    # on a page switch turned a visit to Derive calibration into lost work.
    if state.uploaded_cleared:
        state.target = None
        state.guessed_fields = set()
        state.target_laser_wl_nm = None
        state.uploaded_cleared = False
else:
    state.uploaded_cleared = False
    payload = uploaded.getvalue()
    already = state.target
    if (
        already is None
        or Path(uploaded.name).suffix.lower() != f".{already.filetype}"
        or files_changed([payload], [already])
    ):
        try:
            state.target = load_spectrum(payload, uploaded.name)
        except IngestError as err:
            state.target = None
            st.error(str(err), icon=":material/error:")
        else:
            # Prefill from whatever the file already told us. These are
            # suggestions shown in editable fields, not commitments -- a header
            # can be stale, and the contributor is the one who knows.
            fields, guessed_wl = guess_from_metadata(state.target.source_metadata)
            # Keep the units the user just chose: they describe the file, and
            # rebuilding the acquisition from guesses would silently reset them.
            fields.setdefault("units", state.acquisition.units)
            state.acquisition = Acquisition(**fields)
            state.guessed_fields = set(fields) | (
                {"laser_wl_nm"} if guessed_wl else set()
            )
            state.target_laser_wl_nm = guessed_wl
    else:
        # A renamed copy can reuse the parsed spectrum and its measurement edits.
        already.filename = uploaded.name

st.info(
    "**A spectrum file is sufficient to export NeXus.** Any format "
    "ramanchada2 reads becomes a NeXus record. Every input below — "
    "instrument profile, calibration, preprocessing, measurement detail — "
    "is optional and enriches the record.",
    icon=":material/bolt:",
)

# A fit on the Derive page is only usable here once it has been saved to the
# optical path. Visitors who derived one and switched pages hit exactly this
# dead end — an empty picker and no calibrated export — so name it and the way
# out the moment they arrive, before the waiting-for-a-file stop.
if state.draft.fitted is not None and not state.draft.saved:
    st.warning(
        "A calibration derived on the **Derive calibration** page is not "
        "yet saved. This page applies only calibrations saved to an optical "
        "path: complete the **Save to optical path** form there, then "
        "select the calibration here.",
        icon=":material/save:",
    )

target = state.target

if target is None:
    st.caption(
        f"Waiting for a file. Accepted formats: {_FORMATS}. "
        "Apart from the file, only the x-axis units and the laser "
        "wavelength are required."
    )
    st.stop()


# --- what was loaded -------------------------------------------------------

if uploaded is None:
    # The uploader resets on navigation; say what is on screen so a retained
    # spectrum is never mistaken for a stale artifact of the last visit.
    st.caption(
        f"Showing **{target.filename}**, loaded earlier in this session. "
        "Upload a file to replace it."
    )

low, high = target.x_range
meta_cols = st.columns(4)
meta_cols[0].metric("Points", f"{target.n_points:,}")
meta_cols[1].metric("Range", f"{low:,.0f}–{high:,.0f}")
meta_cols[2].metric("Format", target.filetype.upper())
meta_cols[3].metric("Fields read", len(target.source_metadata))


# --- optional preprocessing -------------------------------------------------

if not state.target_steps:
    state.target_steps = [
        PreprocessStep(op="trim", enabled=False),
        PreprocessStep(op="baseline", enabled=False, params={"method": "snip"}),
    ]

with st.expander("Preprocess this spectrum", icon=":material/tune:"):
    st.caption(
        "Optional; applied before calibration and export. Cropping and "
        "baseline removal are the most common."
    )
    for index, step in enumerate(state.target_steps):
        step.enabled = st.checkbox(
            step.display_label(), value=step.enabled, key=f"tgt_{index}"
        )
        if not step.enabled:
            continue
        if step.op == "trim":
            cols = st.columns(2)
            step.params["min"] = cols[0].number_input(
                "From", value=float(step.params.get("min", low)), key=f"tgt_min{index}"
            )
            step.params["max"] = cols[1].number_input(
                "To", value=float(step.params.get("max", high)), key=f"tgt_max{index}"
            )
        elif step.op == "baseline":
            cols = st.columns(2)
            methods = list(BASELINE_METHODS)
            current = str(step.params.get("method", "snip"))
            step.params["method"] = cols[0].selectbox(
                "Method",
                options=methods,
                index=methods.index(current) if current in methods else 0,
                key=f"tgt_bl{index}",
            )
            step.params["niter"] = cols[1].number_input(
                "Iterations",
                value=int(step.params.get("niter", 30)),
                step=1,
                key=f"tgt_ni{index}",
            )

try:
    working_spectrum, target_applied = apply_steps(target.spectrum, state.target_steps)
except PreprocessError as err:
    working_spectrum, target_applied = target.spectrum, []
    st.error(str(err), icon=":material/error:")
if target_applied:
    st.caption("Applied: " + " → ".join(target_applied))


# --- optional instrument profile -------------------------------------------

profiles = state.library.profiles
options: list[str | None] = [None] + [p.id for p in profiles]
current = state.active_profile_id if state.active_profile_id in options else None

selected = st.selectbox(
    "Instrument profile (optional)",
    key="target_profile",
    options=options,
    index=options.index(current),
    format_func=lambda pid: (
        "No profile — export without instrument metadata"
        if pid is None
        else f"{state.library.get(pid).name} · {state.library.get(pid).describe()}"
    ),
    help="Profiles add instrument metadata to the file and can carry a calibration.",
)
state.set_active_profile(selected)
profile = state.active_profile

if not profiles:
    st.caption(
        "No instrument profiles are defined. Export works without one; add "
        "a profile on the Instruments page to include instrument metadata."
    )

# Which configuration of that instrument. The wavelength and the calibration
# both belong to the path, so this choice matters more than the instrument.
if profile is not None and len(profile.optical_paths) > 1:
    path_ids = [p.id for p in profile.optical_paths]
    chosen_path = st.selectbox(
        "Optical path",
        options=path_ids,
        index=(
            path_ids.index(state.active_optical_path_id)
            if state.active_optical_path_id in path_ids
            else 0
        ),
        format_func=lambda pid: (
            f"{profile.optical_path(pid).op_id} · "
            f"{profile.optical_path(pid).describe()}"
        ),
        help="One instrument, several configurations — each calibrates separately.",
    )
    state.set_active_optical_path(chosen_path)
elif profile is not None and not profile.optical_paths:
    st.caption(
        f"**{profile.name}** has no optical path recorded. Add one on the "
        "Instruments page to record its wavelength and optics."
    )

optical_path = state.active_optical_path


# --- optional calibration ---------------------------------------------------

calibration_record = None
calibrated = None
fitted = None
apply_calibration = False

st.subheader("Apply a calibration")
if optical_path is not None and optical_path.calibrations:
    labels = {c.id: c.label for c in optical_path.calibrations}
    default_id = optical_path.active_calibration_id or optical_path.calibrations[-1].id
    ids = list(labels)
    chosen_id = st.selectbox(
        "Calibration",
        options=[None] + ids,
        index=ids.index(default_id) + 1,
        format_func=lambda cid: "Do not calibrate" if cid is None else labels[cid],
    )
    if chosen_id is not None:
        calibration_record = optical_path.calibration(chosen_id)
        apply_calibration = True
elif optical_path is not None:
    st.caption(
        f"Optical path {optical_path.op_id} has no saved calibration. "
        "Derive one on the Derive calibration page, or export with an "
        "uncorrected axis."
    )
else:
    st.caption(
        "Select an instrument and optical path above to apply one of its "
        "calibrations. Without one the spectrum is exported uncorrected."
    )

if apply_calibration and calibration_record is not None:
    if state.acquisition.units == "pixel":
        st.error(
            "This calibration was derived on a Raman-shift or wavelength "
            "axis; applying it to a detector-pixel axis has no established "
            "conversion. The spectrum will be exported uncalibrated.",
            icon=":material/error:",
        )
        calibration_record = None
    elif calibration_record.wavelength_mismatch(
        optical_path.laser_wl_nm if optical_path else None
    ):
        st.error(
            f"“{calibration_record.label}” was derived at "
            f"{calibration_record.laser_wl_nm:g} nm, but "
            f"{optical_path.op_id} now records "
            f"{optical_path.laser_wl_nm:g} nm. The spectrum will be "
            "exported uncalibrated; re-derive the calibration for the "
            "current wavelength.",
            icon=":material/error:",
        )
        calibration_record = None
    else:
        try:
            engine = get_engine(calibration_record.engine_id)
            fitted = engine.load(calibration_record.model)
            # The preprocessed spectrum, not the raw one: otherwise cropping
            # and baseline removal would be discarded the moment a calibration
            # was applied, which is worse than not offering them.
            calibrated = fitted.apply(
                working_spectrum, spe_units=state.acquisition.units
            )
        except (CalibrationError, KeyError, ValueError) as err:
            calibrated = None
            calibration_record = None
            st.error(
                f"Could not apply this calibration: {err}. The spectrum "
                "will be exported uncalibrated.",
                icon=":material/warning:",
            )


if fitted is not None and calibration_record is not None:
    with st.expander("Explore this calibration", icon=":material/search:"):
        st.caption(
            f"Derived {calibration_record.created:%Y-%m-%d} with "
            f"`{calibration_record.recipe_id}`."
        )
        describe = getattr(fitted, "describe", None)
        if describe is not None:
            st.dataframe(
                pd.DataFrame(describe(), columns=["Property", "Value"]),
                width="stretch",
                hide_index=True,
            )
        figure = getattr(fitted, "figure", None)
        if figure is not None:
            drawn = figure()
            if drawn is not None:
                st.pyplot(drawn, width="stretch")
        for source in calibration_record.sources:
            st.caption(f"{source.slot}: {source.filename}")


# --- chart ------------------------------------------------------------------

axis_units = state.acquisition.units
if calibrated is not None:
    corrections = getattr(fitted, "corrections", lambda: "calibrated")()
    show_twin(
        ("As measured", (working_spectrum.x, working_spectrum.y)),
        (corrections.capitalize(), (calibrated.x, calibrated.y)),
        x_title=x_title(axis_units),
        caption=f"Left axis as measured, right axis {corrections}.",
    )
else:
    show_spectrum(
        {target.filename: (working_spectrum.x, working_spectrum.y)},
        x_title=x_title(axis_units),
    )


# --- how it was measured ----------------------------------------------------

st.subheader("Measurement")
st.caption(
    "Two values are mandatory: the x-axis units, which determine whether "
    "the axis holds Raman shifts or wavelengths, and the excitation "
    "wavelength, required to convert between them and to compare records. "
    "The remaining fields follow the CHARISMA/VAMAS reporting template; "
    "complete those available."
)

acq = state.acquisition

if state.guessed_fields:
    st.caption(
        ":material/auto_awesome: Prefilled from the file header: "
        f"{', '.join(sorted(f.replace('_', ' ') for f in state.guessed_fields))}. "
        "Review these values; header metadata can be outdated."
    )

core = st.columns(3)
core[0].text_input(
    "X axis units",
    value=UNIT_LABELS[acq.units],
    disabled=True,
    help="Set with the file uploader above.",
)

# The optical path is authoritative when one is chosen -- the wavelength is a
# property of the path, not the instrument. Otherwise fall back to what the
# file claimed, and let the user override.
path_wl = optical_path.laser_wl_nm if optical_path else None
prefill_wl = path_wl if path_wl is not None else state.target_laser_wl_nm
laser_wl = core[1].number_input(
    "Laser wavelength (nm)",
    value=float(prefill_wl) if prefill_wl else 0.0,
    step=1.0,
    format="%.2f",
    help=(
        "Taken from the selected optical path, otherwise read from the file if "
        "it says. Record it on the optical path to stop retyping it."
    ),
    disabled=path_wl is not None,
    # A new sample must not inherit the previous sample's widget value.
    key=f"target_wl_{target.filetype}_{target.sha256}" if path_wl is None else None,
)
if path_wl is None:
    state.target_laser_wl_nm = laser_wl or None
acq.sample = (
    core[2].text_input("Sample", value=acq.sample or "", placeholder="e.g. polystyrene")
    or None
)

with st.expander("More measurement detail (optional)", icon=":material/notes:"):
    row = st.columns(3)
    acq.op_id = (
        row[0].text_input(
            "Optical path ID",
            value=acq.op_id or "",
            help=(
                "Which optical path was used. One instrument often has "
                "several — different grating, objective or slit — and each "
                "calibrates differently."
            ),
        )
        or None
    )
    acq.integration_time_ms = (
        row[1].number_input(
            "Integration time (ms)",
            value=float(acq.integration_time_ms or 0.0),
            step=100.0,
        )
        or None
    )
    acq.power_meter_mw = (
        row[2].number_input(
            "Power at sample (mW)", value=float(acq.power_meter_mw or 0.0), step=0.1
        )
        or None
    )

    row = st.columns(3)
    acq.laser_power_percent = (
        row[0].number_input(
            "Laser power (%)", value=float(acq.laser_power_percent or 0.0), step=1.0
        )
        or None
    )
    acq.temperature_c = (
        row[1].number_input(
            "Temperature (°C)", value=float(acq.temperature_c or 0.0), step=1.0
        )
        or None
    )
    acq.background = (
        row[2].selectbox("Background", options=[None] + BACKGROUND_CHOICES) or None
    )

effective_wl = path_wl if path_wl is not None else (laser_wl or None)
missing = missing_minimum(optical_path, effective_wl)


# --- downloads --------------------------------------------------------------

st.subheader("Download")

export_spectrum = calibrated if calibrated is not None else working_spectrum
nexus_bytes = None

if missing:
    st.info(
        f"Add the {' and '.join(missing)} to export NeXus. Everything else on "
        "this page is optional.",
        icon=":material/edit_note:",
    )
else:
    try:
        nexus_bytes = spectrum_to_nexus(
            export_spectrum,
            profile=profile,
            optical_path=optical_path,
            calibration=calibration_record,
            original_filename=target.filename,
            acquisition=acq,
            laser_wl_nm=effective_wl,
            source_metadata=target.source_metadata,
            extra_metadata=(
                {"preprocessing": " -> ".join(target_applied)}
                if target_applied
                else None
            ),
        )
    except Exception as err:  # noqa: BLE001 - the floor must explain itself
        st.error(f"NeXus export failed: {err}", icon=":material/error:")

buttons = st.container(horizontal=True)
if nexus_bytes is not None:
    buttons.download_button(
        "Download NeXus",
        data=nexus_bytes,
        file_name=nexus_filename(target.filename),
        mime="application/x-hdf5",
        icon=":material/download:",
        type="primary",
    )
buttons.download_button(
    "Download CSV",
    data="".join(io_write_csv(export_spectrum.x, export_spectrum.y)),
    file_name=f"{nexus_filename(target.filename)[:-4]}.csv",
    mime="text/csv",
    icon=":material/download:",
)

if calibrated is None:
    if nexus_bytes is not None:
        st.success(
            "Ready — a valid, shareable NeXus record, without calibration.",
            icon=":material/check_circle:",
        )
else:
    st.caption(f"Exported with calibration “{calibration_record.label}” applied.")
    if nexus_bytes is not None:
        st.success(
            "Ready — a valid, shareable NeXus record, with the calibration applied.",
            icon=":material/check_circle:",
        )

    # The interoperable form of the calibration itself: a curve of points plus
    # metadata that reads without ramanchada2, per CWA 18133:2024 section 8.
    calmodel = x_calibration_model(fitted)
    if calmodel is not None:
        # The working spectrum's own (post-crop) range, in cm-1 -- not the
        # raw upload's, and not whatever unit it happens to be in: export_cwa_x
        # always labels the sampled curve cm-1.
        bounds = cm1_bounds(working_spectrum, axis_units, effective_wl)
        if bounds is None:
            st.info(
                "The calibration curve file requires a Raman-shift range to "
                "sample; this spectrum's axis cannot be converted to one "
                "(detector pixels, or nm without an excitation wavelength). "
                "This download is not offered.",
                icon=":material/block:",
            )
        else:
            try:
                csv_text, json_text = export_x_files(
                    calmodel,
                    spectral_range=bounds,
                    metadata={
                        "instrument": profile.describe() if profile else "",
                        "profile": profile.name if profile else "",
                        "recipe": calibration_record.recipe_id,
                    },
                )
            except CwaExportError:
                pass
            else:
                with st.expander(
                    "Calibration file (CWA18133:2024 §8)",
                    icon=":material/description:",
                ):
                    st.caption(
                        "The calibration itself, as a curve of points plus "
                        "metadata — readable without ramanchada2."
                    )
                    cwa = st.container(horizontal=True)
                    cwa.download_button(
                        "Curve (CSV)",
                        data=csv_text,
                        file_name="calibration.csv",
                        mime="text/csv",
                        icon=":material/download:",
                    )
                    cwa.download_button(
                        "Metadata (JSON)",
                        data=json_text,
                        file_name="calibration.json",
                        mime="application/json",
                        icon=":material/download:",
                    )

with st.expander("Metadata read from the file", icon=":material/description:"):
    if target.source_metadata:
        st.json(target.source_metadata, expanded=False)
    else:
        st.caption(
            "This format carried no metadata. The export is unaffected; "
            "instrument metadata can be supplied through a profile."
        )
