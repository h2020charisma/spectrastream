import streamlit as st

from spectrastream.ingest import SUPPORTED_FORMATS
from ui.state import get_state

state = get_state()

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
    "📖 New here? See the [User guide]"
    "(https://h2020charisma.github.io/spectrastream/) for the full workflow."
)

# Instrument first: a calibration can only be derived for — and later applied
# from — an optical path, so the route to a calibrated export starts here.
# The plain conversion floor (no profile needed) is named on its own card.
left, middle, right = st.columns(3)
with left:
    with st.container(border=True):
        st.markdown("**1 · Set up an instrument**")
        st.caption(
            "Describe your instrument and its optical paths first — the "
            "laser wavelength and any calibration live on the path. Stays in "
            "this browser and enriches every file you export."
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
            "the optical path** — only then does Apply & export offer it."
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
            "Drop in a spectrum, apply a saved calibration if you have one, "
            "and download NeXus. No instrument profile needed for an "
            "uncalibrated record."
        )
        st.page_link(
            "app_pages/convert.py",
            label="Apply and export",
            icon=":material/upload_file:",
        )

st.subheader("What you need")
st.markdown(
    """
    - **Nothing at all** for the NeXus floor — just a spectrum file, its x
      axis units and the laser wavelength.
    - **An instrument with an optical path** (recording its laser wavelength)
      before you can derive or apply a calibration — a calibration belongs to
      a path, never to the instrument.
    - **Reference measurements** if you want calibration. Which ones depends on
      the protocol you pick: the CHARISMA route uses a neon lamp for the shape
      of the wavenumber axis and a silicon wafer for its zero, and either can
      stand alone.
    - A **standard reference material** measurement if you also want relative
      intensity calibration.
    """
)

if state.library.profiles:
    st.caption(
        f"{len(state.library.profiles)} instrument profile(s) saved in this browser."
    )

with st.expander("About this alpha", icon=":material/info:"):
    st.markdown(
        """
        SpectraStream is a demonstrator for FAIR analytical data built on
        [ramanchada2](https://github.com/h2020charisma/ramanchada2) and the
        [CHARISMA](https://www.h2020charisma.eu/) calibration protocols. It is
        not a batch tool — for that, use ramanchada2 directly or
        [Oranchada](https://github.com/h2020charisma/oranchada).

        Instrument profiles are stored **in your browser**, not on the server.
        Clearing site data removes them, so export anything you want to keep.

        - [User guide](https://h2020charisma.github.io/spectrastream/)
        - [Report a bug](https://github.com/h2020charisma/spectrastream/issues)
        - [Discussions](https://github.com/h2020charisma/spectrastream/discussions)
        """
    )
