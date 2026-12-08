# pyvirtualcam Virtual-Camera Output Reference

## Status

- ProjectBlur status: Current virtual-camera output backend (`DEC-009`);
  throughput and target-application compatibility pending
- Platform: Windows, Linux, macOS, each through a driver installed separately
- Reviewed: 2026-08-30

## Primary Sources

- Repository: https://github.com/letmaik/pyvirtualcam
- Package: https://pypi.org/project/pyvirtualcam/
- Version installed and verified here: 0.15.0
  (`pyvirtualcam-0.15.0-cp313-cp313-win_amd64.whl`)

## License

**GPL-2.0.** The installed distribution declares
`Classifier: License :: OSI Approved :: GNU General Public License v2 (GPLv2)`
and carries its licence file under
`.venv/Lib/site-packages/pyvirtualcam-0.15.0.dist-info/licenses/`.

This differs from ProjectBlur's own MIT licence. ProjectBlur therefore keeps
`pyvirtualcam` out of its default dependency set: `pyproject.toml` exposes it
as the optional `virtualcam` extra, so an MIT install does not pull GPL-2.0
code in by default. Whether a distributed ProjectBlur build may bundle it is an
**open question**, recorded in `docs/RELEASE_PLAN.md` and `TASKS.md`. Do not
ship a packaged build containing this dependency until that question has a
recorded answer.

The screen-ingestion dependency it works alongside, `mss` 10.2.0, is MIT
(https://github.com/BoboTiG/python-mss) and raises no equivalent question.

## Findings

`pyvirtualcam` does not implement a camera driver. It writes frames into a
virtual-camera driver that another product already installed, and selects one
automatically:

- Windows: the virtual camera registered by the OBS Studio 26-or-newer
  installer, enumerating as `OBS Virtual Camera`. Unity Capture is an
  alternative backend.
- Linux: `v4l2loopback`.
- macOS: the OBS backend.

If no such driver is present, opening a camera fails. ProjectBlur reports that
as an actionable configuration error naming the drivers to install, rather than
attempting to install one.

`pyvirtualcam.Camera` accepts `fmt=PixelFormat.BGR`, which matches the layout
OpenCV already produces, so ProjectBlur adds no colour conversion to the frame
path. The camera negotiates one fixed frame size; the publisher fits every
source frame to that size before sending.

## Verification Performed

On Windows 11 with OBS Studio's virtual camera installed, a 1280x720 solid-red
BGR frame published through ProjectBlur's `PyVirtualCamSink` was read back from
the resulting DirectShow device as `B=0 G=0 R=253`, confirming that a consumer
application receives ProjectBlur's published frames. The device reported itself
as `OBS Virtual Camera` on backend `obs`.

## ProjectBlur Integration

ProjectBlur did not copy or vendor this package. It is consumed through the
ProjectBlur-owned `VirtualCameraSink` protocol in
`src/projectblur/pipeline/virtual_camera.py`, so the backend can be replaced
without touching the publishing loop, the detector, or the anonymizer. The
import is lazy, so code paths that never open a camera do not require the
package to be installed.

## Superseded Work

This replaces the ProjectBlur-owned Windows Media Foundation media source
described in `windows_virtual_camera.md`, which was removed on 2026-08-26. That
record remains for the decision history; it is not a current component.
