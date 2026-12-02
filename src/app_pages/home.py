import streamlit as st

from spectrastream.ingest import SUPPORTED_FORMATS
from ui.state import get_state

state = get_state()
GUIDE_URL = "https://github.com/h2020charisma/spectrastream/blob/main/USER_GUIDE.md"

st.subheader("Any spectrum in, FAIR data out")
st.markdown(
    """
    Upload a Raman spectrum in almost any vendor format and get back a
    **NeXus** file — the open, self-describing format for analytical data.
    Calibration is optional: if you have reference measurements, the axis is
    corrected before the file is written; if you do not, you still get a valid,
    shareable record.
    """
)
st.caption(
    "Accepted spectrum formats: " + ", ".join(f".{f}" for f in SUPPORTED_FORMATS) + "."
)
st.markdown(
    f"New users should consult the [User guide]({GUIDE_URL}) for the complete workflow."
)

# Instrument first: a calibration can only be derived for — and later applied
# from — an optical path, so the route to a calibrated export starts here.
# The plain conversion floor (no profile needed) is named on its own card.
left, middle, right = st.columns(3)
with left:
    with st.container(border=True):
        st.markdown("**1 · Set up an instrument**")
        st.caption(
            "Describe the instrument and its optical paths first: the laser "
            "wavelength and all calibrations are recorded on the path. "
            "Definitions are stored in this browser and enrich every "
            "exported file."
        )
        st.page_link(
            "app_pages/profiles.py",
            label="Set up an instrument",
            icon=":material/precision_manufacturing:",
        )
with middle:
    with st.container(border=True):
        st.markdown("**2 · Derive calibration**")
        st.caption(
            "Derive a calibration from reference spectra and **save it to "
            "the optical path**; Apply & export offers calibrations only "
            "after they are saved."
        )
        st.page_link(
            "app_pages/calibrate.py",
            label="Derive a calibration",
            icon=":material/tune:",
        )
with right:
    with st.container(border=True):
        st.markdown("**3 · Apply & export**")
        st.caption(
            "Upload a spectrum, apply a saved calibration where available, "
            "and download NeXus. An instrument profile is not required for "
            "an uncalibrated record."
        )
        st.page_link(
            "app_pages/convert.py",
            label="Apply and export",
            icon=":material/upload_file:",
        )

st.subheader("What you need")
st.markdown(
    """
    - **A spectrum file, its x-axis units and the laser wavelength** are
      sufficient for a valid NeXus record; nothing else is required.
    - **An instrument with an optical path** (recording its laser
      wavelength) must exist before a calibration can be derived or
      applied — a calibration belongs to a path, never to the instrument.
    - **Reference measurements** for the calibration protocol chosen: the
      CHARISMA route uses a neon lamp for the shape of the wavenumber axis
      and a silicon wafer for its zero; either can stand alone.
    - A **standard reference material** measurement for relative intensity
      calibration.
    """
)

if state.library.profiles:
    st.caption(
        f"{len(state.library.profiles)} instrument profile(s) saved in this browser."
    )

with st.expander("About this alpha", icon=":material/info:"):
    st.markdown(
        f"""
        SpectraStream is a demonstrator for FAIR analytical data built on
        [ramanchada2](https://github.com/h2020charisma/ramanchada2) and the
        [CHARISMA](https://www.h2020charisma.eu/) calibration protocols. It
        is not intended for batch processing; use
        [ramanchada2](https://github.com/h2020charisma/ramanchada2) or
        [Oranchada](https://github.com/h2020charisma/oranchada) directly for
        that purpose.

        Instrument profiles are stored **in your browser**, not on the
        server. Clearing site data removes them; export a backup of anything
        you wish to retain.

        - [User guide]({GUIDE_URL})
        - [Report a bug](https://github.com/h2020charisma/spectrastream/issues)
        - [Discussions](https://github.com/h2020charisma/spectrastream/discussions)
        """
    )
