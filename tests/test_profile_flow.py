"""Interaction tests for the profile lifecycle.

Render smoke tests are not enough: creating an instrument and finding it still
absent is exactly the kind of bug that renders perfectly. These drive the real
widgets and assert on what the user would see next.

The browser-storage bridge cannot run in AppTest, so ``_answer_browser``
simulates what the component reports back -- which is the code path that makes
the difference between the library surviving a rerun and being clobbered.
"""

import hashlib
from io import BytesIO
from unittest.mock import patch

import h5py
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from spectrastream.profiles import InstrumentProfile, OpticalPath, SourceFile
from ui.localstore import COMPONENT_KEY

APP = "src/streamlit_app.py"


def _answer_browser(at, text=None, available=True):
    """Pretend the localStorage component replied with ``text``."""
    at.session_state[COMPONENT_KEY] = {
        "state": {"available": available, "text": text, "error": None}
    }
    return at


def _state(at):
    return at.session_state["spectrastream"]


def _queue_save(at, library):
    """Queue a write the way profile_store.request_save does.

    Set directly rather than by calling request_save: outside a script run
    there is no ScriptRunContext, so `st.session_state` writes go nowhere.
    """
    from ui.localstore import serialise
    from ui.profile_store import _CLEAR_KEY, _PENDING_KEY

    at.session_state[_PENDING_KEY] = serialise(library)
    if _CLEAR_KEY in at.session_state:
        del at.session_state[_CLEAR_KEY]


def _goto(at, page):
    """AppTest drives one script; run the page directly with shared state."""
    page_at = AppTest.from_file(page)
    page_at.session_state["spectrastream"] = _state(at)
    page_at.run(timeout=60)
    return page_at


def test_created_instrument_is_visible_afterwards():
    """The reported bug: create an instrument, page still says there are none."""
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None)
    at.run(timeout=60)

    state = _state(at)
    state.library.upsert(InstrumentProfile(name="My rig"))

    # The save queues a write and reruns, exactly as the dialog does.
    _queue_save(at, state.library)
    at.run(timeout=60)

    assert [p.name for p in _state(at).library.profiles] == ["My rig"]

    page = _goto(at, "src/app_pages/profiles.py")
    assert not page.exception
    assert not any("No instruments yet" in i.value for i in page.info)


def test_a_stale_browser_echo_does_not_wipe_a_fresh_edit():
    """Storage always lags a save by at least one rerun. Re-reading it every
    run would silently replace what the user just entered."""
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None)
    at.run(timeout=60)

    state = _state(at)
    state.library.upsert(InstrumentProfile(name="Just created"))

    # Browser still reports the pre-save contents.
    _answer_browser(at, text='{"schema_version": 2, "profiles": []}')
    at.run(timeout=60)

    assert [p.name for p in _state(at).library.profiles] == ["Just created"]


def test_a_queued_write_survives_a_run_where_the_browser_is_silent():
    """Popping the pending write and then returning early would drop the save."""
    from ui.profile_store import _PENDING_KEY

    at = AppTest.from_file(APP)
    at.run(timeout=60)  # no browser answer at all

    state = _state(at)
    state.library.upsert(InstrumentProfile(name="Pending rig"))
    _queue_save(at, state.library)

    at.run(timeout=60)
    assert _PENDING_KEY in at.session_state, "the queued write was thrown away"


def test_profiles_load_from_storage_once_then_memory_wins():
    stored = (
        '{"schema_version": 2, "profiles": [{"id": "abc", "name": "Stored rig",'
        ' "optical_paths": []}]}'
    )
    at = AppTest.from_file(APP)
    _answer_browser(at, text=stored)
    at.run(timeout=60)

    state = _state(at)
    assert [p.name for p in state.library.profiles] == ["Stored rig"]
    assert state.library_loaded

    state.library.profiles[0].name = "Renamed in memory"
    at.run(timeout=60)
    assert _state(at).library.profiles[0].name == "Renamed in memory"


def test_unavailable_storage_is_surfaced_not_silent():
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None, available=False)
    at.run(timeout=60)
    assert _state(at).storage_persistent is False

    page = _goto(at, "src/app_pages/profiles.py")
    assert any("local storage" in w.value for w in page.warning)


def test_units_are_asked_alongside_the_uploader():
    """Nothing in a data file says whether x is cm-1, nm or pixels, so the
    question has to come with the file -- not after it has been plotted and
    labelled under a guess."""
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None)
    at.run(timeout=60)

    page = _goto(at, "src/app_pages/convert.py")
    assert not page.exception
    assert page.file_uploader

    units = [s for s in page.selectbox if "units" in s.label.lower()]
    assert units, "the units question is missing"
    assert len(page.selectbox) == 1, "nothing else should be asked before a file"


def _wavelength(at):
    return next(w for w in at.number_input if w.label == "Laser wavelength (nm)")


def test_removing_the_file_clears_the_spectrum(silicon_path):
    at = _answer_browser(AppTest.from_file(APP, default_timeout=60)).run()
    at.switch_page("app_pages/convert.py").run()
    data = silicon_path.read_bytes()
    at.file_uploader[0].upload(silicon_path.name, data).run()
    _wavelength(at).set_value(633.0).run()
    at.file_uploader[0].clear().run()
    assert not at.exception
    assert _state(at).target is None
    assert not at.download_button

    at.file_uploader[0].upload(silicon_path.name, data).run()
    assert _wavelength(at).value == 0.0


def test_renamed_sample_exports_under_its_current_name_after_navigation(silicon_path):
    at = _answer_browser(AppTest.from_file(APP, default_timeout=60)).run()
    at.switch_page("app_pages/convert.py").run()
    data = silicon_path.read_bytes()
    at.file_uploader[0].upload(silicon_path.name, data).run()
    _wavelength(at).set_value(633.0).run()
    at.switch_page("app_pages/home.py").run()
    at.switch_page("app_pages/convert.py").run()
    assert any("loaded earlier in this session" in c.value for c in at.caption)
    assert _wavelength(at).value == 633.0

    # AppTest exposes button labels. Capture the actual files offered as well.
    with patch.object(
        DeltaGenerator,
        "download_button",
        autospec=True,
        side_effect=DeltaGenerator.download_button,
    ) as buttons:
        at.file_uploader[0].upload("renamed.csv", data).run()
    assert not at.exception
    downloads = {call.args[1]: call.kwargs for call in buttons.call_args_list}
    assert downloads["Download CSV"]["file_name"] == "renamed.csv"
    nexus = downloads["Download NeXus"]
    assert nexus["file_name"] == "renamed.nxs"
    with h5py.File(BytesIO(nexus["data"])) as root:
        entry = next(iter(root.values()))
        assert entry["parameters/source_file"].asstr()[()] == "renamed.csv"

    # A new measurement can arrive under the same name.
    replacement = b"100,15\n200,16\n300,17\n"
    at.file_uploader[0].set_value(("renamed.csv", replacement, "text/csv")).run()
    assert _wavelength(at).value == 0.0
    # The extension selects the parser, even when the bytes match the last file.
    at.file_uploader[0].set_value(("renamed.unknown", replacement, "text/plain")).run()
    assert any("renamed.unknown" in error.value for error in at.error)
    assert not at.download_button


def test_path_wavelength_takes_precedence_without_replacing_sample_edit(
    neon_path, silicon_path
):
    at = _answer_browser(AppTest.from_file(APP, default_timeout=60)).run()
    profile = InstrumentProfile(name="Lab rig")
    profile.add_optical_path(OpticalPath(op_id="OP1", laser_wl_nm=532))
    _state(at).library.upsert(profile)
    unmeasured = InstrumentProfile(name="Unmeasured rig")
    unmeasured.add_optical_path(OpticalPath(op_id="OP1"))
    _state(at).library.upsert(unmeasured)
    at.switch_page("app_pages/convert.py").run()
    at.file_uploader[0].upload(neon_path.name, neon_path.read_bytes()).run()
    _wavelength(at).set_value(633.0).run()
    at.switch_page("app_pages/home.py").run()
    at.switch_page("app_pages/convert.py").run()
    assert _wavelength(at).value == 633.0

    def profile_picker():
        return next(
            w for w in at.selectbox if w.label == "Instrument profile (optional)"
        )

    profile_picker().select(profile.id).run()
    assert _wavelength(at).disabled and _wavelength(at).value == 532.0
    profile_picker().select(unmeasured.id).run()
    assert _wavelength(at).value == 633.0
    at.file_uploader[0].upload(silicon_path.name, silicon_path.read_bytes()).run()
    assert _wavelength(at).value == 0.0
    assert "Download NeXus" not in [b.label for b in at.download_button]


def test_save_after_navigation_records_the_references_used_to_fit(
    neon_path, silicon_path
):
    at = _answer_browser(AppTest.from_file(APP, default_timeout=60)).run()
    profile = InstrumentProfile(name="Lab rig")
    profile.add_optical_path(OpticalPath(op_id="OP1", laser_wl_nm=532))
    _state(at).library.upsert(profile)
    at.switch_page("app_pages/calibrate.py").run()

    expected = []
    for slot, path in (("neon", neon_path), ("si", silicon_path)):
        data = path.read_bytes()
        at.file_uploader(key=f"slot_rc2.ne_si_{slot}").upload(path.name, data).run()
        expected.append(
            SourceFile(
                slot=slot, filename=path.name, sha256=hashlib.sha256(data).hexdigest()
            )
        )
    next(b for b in at.button if b.label == "Derive calibration").click().run()
    at.switch_page("app_pages/convert.py").run()
    assert any("not yet saved" in w.value for w in at.warning)
    at.switch_page("app_pages/calibrate.py").run()
    next(b for b in at.button if b.label.startswith("Save to Lab rig")).click().run()
    assert not at.exception
    (record,) = _state(at).active_optical_path.calibrations
    assert record.sources == expected


def test_no_success_banner_when_the_nexus_record_could_not_be_written(target_spectrum):
    """The reported bug: the "Ready" banner fired regardless of whether the
    NeXus writer actually produced bytes -- it was gated only on whether a
    calibration was applied, never on write success. With no laser
    wavelength recorded, missing_minimum stays non-empty and nexus_bytes is
    never produced, so no "Ready" banner should appear.
    """
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None)
    at.run(timeout=60)

    state = _state(at)
    state.target = target_spectrum

    page = _goto(at, "src/app_pages/convert.py")
    assert not page.exception
    assert not any("Ready" in s.value for s in page.success)


def test_calibrate_page_reaches_the_protocol_choice_for_a_real_path():
    at = AppTest.from_file(APP)
    _answer_browser(at, text=None)
    at.run(timeout=60)

    profile = InstrumentProfile(name="Lab rig")
    profile.add_optical_path(OpticalPath(op_id="OP1", laser_wl_nm=532))
    state = _state(at)
    state.library.upsert(profile)
    state.set_active_profile(profile.id)

    page = _goto(at, "src/app_pages/calibrate.py")
    assert not page.exception
    # Got past instrument and path selection to protocol selection.
    assert page.segmented_control, "no protocol chooser rendered"
    assert page.file_uploader, "no reference-spectrum uploaders rendered"
