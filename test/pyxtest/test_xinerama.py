# SPDX-License-Identifier: MIT
#
# Tests for XINERAMA (PanoramiX / pseudoramiX) extension.

import pytest
from proto import randr, xinerama
from xclient import Extension, RawX11Connection, X11Reply


class TestPseudoramiXGetState:
    @pytest.mark.swapped_client
    def test_xinerama_get_state_window_swapped(self, xserver, xclient_swapped):
        """
        SProcPseudoramiXGetState was missing swapl(&stuff->window).
        Without it, dixLookupWindow fails → BadWindow error.

        Fixed in commit 6c51a0f9053c ("pseudoramiX: add missing byte
        swapping in various fields").
        """
        conn = xclient_swapped

        ext = conn.query_extension(Extension.XINERAMA)
        if not ext:
            pytest.skip("XINERAMA extension not available")

        req = xinerama.GetStateRequest(
            opcode=ext.opcode,
            window=conn.root_window,
        )
        conn.send_request(req)
        resp = conn.recv_response(timeout=5.0)

        assert xserver.is_alive, "Server crashed"
        assert isinstance(resp, X11Reply), (
            f"Expected reply from GetState, got {resp} - "
            "window field not swapped → BadWindow"
        )


class TestPseudoramiXGetScreenCount:
    @pytest.mark.swapped_client
    def test_xinerama_get_screen_count_window_swapped(self, xserver, xclient_swapped):
        """
        SProcPseudoramiXGetScreenCount was missing swapl(&stuff->window).
        Without it, dixLookupWindow fails → BadWindow error.

        Fixed in commit 6c51a0f9053c ("pseudoramiX: add missing byte
        swapping in various fields").
        """
        conn = xclient_swapped

        ext = conn.query_extension(Extension.XINERAMA)
        if not ext:
            pytest.skip("XINERAMA extension not available")

        req = xinerama.GetScreenCountRequest(
            opcode=ext.opcode,
            window=conn.root_window,
        )
        conn.send_request(req)
        resp = conn.recv_response(timeout=5.0)

        assert xserver.is_alive, "Server crashed"
        assert isinstance(resp, X11Reply), (
            f"Expected reply from GetScreenCount, got {resp} - "
            "window field not swapped → BadWindow"
        )


class TestPseudoramiXGetScreenSize:
    @pytest.mark.swapped_client
    def test_xinerama_get_screen_size_fields_swapped(self, xserver, xclient_swapped):
        """
        SProcPseudoramiXGetScreenSize was missing swapl(&stuff->window)
        and swapl(&stuff->screen).  Without window swap,
        dixLookupWindow fails → BadWindow error.

        Fixed in commit 6c51a0f9053c ("pseudoramiX: add missing byte
        swapping in various fields").
        """
        conn = xclient_swapped

        ext = conn.query_extension(Extension.XINERAMA)
        if not ext:
            pytest.skip("XINERAMA extension not available")

        req = xinerama.GetScreenSizeRequest(
            opcode=ext.opcode,
            window=conn.root_window,
            screen=0,
        )
        conn.send_request(req)
        resp = conn.recv_response(timeout=5.0)

        assert xserver.is_alive, "Server crashed"
        assert isinstance(resp, X11Reply), (
            f"Expected reply from GetScreenSize, got {resp} - "
            "window/screen fields not swapped"
        )


class TestXineramaSetupProjection:
    @pytest.fixture
    def xserver_args(self):
        return ["-screen", "1", "1024x768x24", "+xinerama"]

    def test_setup_projection_survives_randr_rebuild(self, xvfb):
        conn = RawX11Connection(xvfb.display_num)
        try:
            assert conn.num_screens == 1, "Xinerama must expose one virtual root"

            randr_ext = conn.query_extension(Extension.RANDR)
            assert randr_ext is not None, "RandR extension is required for rebuild test"

            conn.send_request(
                randr.SetScreenSizeRequest(
                    opcode=randr_ext.opcode,
                    window=conn.root_window,
                    # Keep pixel dimensions unchanged; changing physical size still
                    # runs RRScreenSizeNotify() and rebuilds ConnectionInfo.
                    width=1280,
                    height=1024,
                    width_in_millimeters=400,
                    height_in_millimeters=300,
                )
            )
            xinerama_ext = conn.query_extension(Extension.XINERAMA)
            assert xinerama_ext is not None, (
                "RandR resize failed before the setup block could be rebuilt"
            )
            conn.send_request(
                xinerama.GetScreenCountRequest(
                    opcode=xinerama_ext.opcode,
                    window=conn.root_window,
                )
            )
            screen_count_reply = conn.recv_response()
            assert isinstance(screen_count_reply, X11Reply)
            screen_count = int.from_bytes(
                screen_count_reply.data[8:12], byteorder="little"
            )
            assert screen_count >= 2, "Xvfb must expose two physical Xinerama screens"
            assert xvfb.is_alive, "Server crashed while rebuilding connection setup"
        finally:
            conn.close()

        refreshed = None
        swapped = None
        try:
            refreshed = RawX11Connection(xvfb.display_num)
            swapped = RawX11Connection(xvfb.display_num, swapped=True)
            assert refreshed.num_screens == 1
            assert swapped.num_screens == 1
            assert swapped.root_window == refreshed.root_window
            assert swapped.root_visual == refreshed.root_visual
            assert swapped.root_depth == refreshed.root_depth
            assert xvfb.is_alive, "Server crashed during swapped setup serialization"
        finally:
            if refreshed:
                refreshed.close()
            if swapped:
                swapped.close()
