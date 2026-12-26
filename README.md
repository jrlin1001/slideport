# Slideport 1.1

Slideport is an independent local browser app for producing portable Mosaic HTML stories from OMERO.web and PathViewer image links. It runs without an installed copy of Mosaic Viewer or Library. It does not open a Library catalog, modify Mosaic or change images or annotations on OMERO.

## Launch

- **Windows x64 package** — Extract the ZIP first, then double-click **Start Slideport.cmd**. The package includes the Windows embedded Python runtime and its license.
- **Source package** — From the extracted folder, run **python3 app.py** on macOS or Linux, or **py -3 app.py** on Windows. Use Python 3.10 or newer with HTTPS support. All application dependencies are included or part of the Python standard library.
- Keep the launcher running until the browser finishes downloading. Use the printed loopback URL if the browser did not open. The port changes each launch. Opening the static HTML directly will not start a service.

## Connect and export

1. Choose the OMERO.web HTTPS server. Choose **Public access** for public images or **Sign in** for an OMERO account. Sign-in checks available OMERO instances. Select the correct instance if the site lists several. Use an approved temporary password when your site offers one. This app cannot complete interactive SSO or MFA challenges.
2. Paste a single image link or numeric ID. For the built-in test, click **PathViewer example** to fill in [HMS image 1917571](https://omero.hms.harvard.edu/pathviewer/viewer/#?slide=1917571&q_dataset=23166&tabs=VD&cgs=120759&x=18916&y=16110&t=0&z=0&zoom=5.676&rotate=0). Click **Load image**.
3. Review the server thumbnail and pixel dimensions. Choose an output resolution and, for multidimensional images, a single Z plane and time point. Plane numbers in the interface start at 1. The app suggests a size based on channel count and image dimensions. The default for 1917571 is 1,182 × 1,006. Select 2,364 × 2,013 for the larger example.
4. Check the saved groups before adjusting colors, intensity windows, names and visibility. **Include** keeps a marker in that group, and **On** sets its initial visibility. **Active** retains only initially active members. **All** restores inclusion for every row. These buttons act across all groups even if the table is filtered. **Restore saved** resets all membership edits for the selected set.
5. Click **Create Mosaic HTML** and wait for all tiles to finish. **Cancel export** stops after in-flight requests finish. Download the file before starting another export, loading another image, refreshing or disconnecting. The browser chooses the destination and handles filename conflicts.
6. Open the downloaded HTML in a recent Chrome or Edge browser. Turn off networking to verify portability. Use Mosaic's built-in tools to refine the story. Disconnect in Slideport, then stop the launcher with Ctrl+C.

## PathViewer group settings

Slideport reads the channel settings annotation from the same server using the current session. The cgs value in the query or fragment selects its annotation ID. A missing, inaccessible or malformed requested set produces an error. Without cgs the only saved set is selected automatically. If there are several, select a configuration before export. If no set is available, the editor shows inferred groups. Failure to retrieve optional groups is flagged. Suggested groups follow repeated nuclear markers or blocks of five channels.

Each saved group has its own ordered marker list and becomes a waypoint. PathViewer numbers channels from zero. Slideport displays channel numbers starting at one. A marker can belong to several groups. When intensity windows differ, the file carries a separate grayscale plane per distinct range. Colors and visibility can differ while sharing the same plane. Only actual members are included, even when a saved settings dictionary contains extra keys. Each missing individual setting inherits the image default. Empty groups are skipped and the special unnamed group appears as **Unassigned**. Duplicate names get unique suffixes.

The included offline viewer preserves visibility on both waypoint and group selection. A group with every marker off opens dark. Click **All markers off · Show group** in the channel panel to view it, or use the individual eye icons. In Slideport, **Show all** in a group header changes that group's initial state for the next export. To preserve the source exactly, leave the controls as loaded.

## Configure other sites

Edit **servers.txt**, add one trusted OMERO.web HTTPS origin per line and restart. A port is optional. Use the web address. Do not include paths, passwords, query strings or tokens. A launch override like the following replaces the list for this launch only.

    python3 app.py --server https://omero.hms.harvard.edu --server https://omero.example.org

Only configure trusted sites. Check the displayed destination before typing a password. The app rejects redirects, cross-host image links and non-HTTPS OMERO URLs. A pasted link cannot choose a different credential destination.

Supported input patterns include 2163657, /webclient/?show=image-2163657, /webclient/img_detail/2163657/, /iviewer/?images=2163657, /pathviewer/viewer/2163657/ and /pathviewer/viewer/#?slide=2163657. Use a full HTTPS URL for links. If PathViewer uses a different host, enter the numeric image ID on the associated OMERO.web site.

## Scope and interpretation

- The importer resolves the source image ID. It uses WebGateway metadata and independently rendered grayscale JPEG tiles for each selected channel. The output has one resolution with a single tile grid, one Z plane and one time point. It excludes raw intensities and is intended for visual review. Display windows are baked into the JPEGs, so re-export from OMERO to recover clipped signal.
- The saved group settings, Z/T selection and rendering ranges are distinct from the camera. Output fits the full field. Link zoom, position, rotation, ROI annotations, layouts and projections are excluded. The thumbnail shows the server view. Inverted, nonlinear and LUT-based displays may differ from the source. Slideport warns when such settings are detected.
- Physical scale uses matching positive X and Y pixel sizes and the selected downsample. Repeated channel labels are disambiguated by channel number. Title, image ID and selected marker names can be identifying. Review all content before distribution.
- Limits per export are 4,000 tiles, 500 MB of source JPEGs and 512 source channels. Base64 adds about a third to tile size. The HTML also includes viewer code and a reserved settings area. Choose lower resolution or fewer markers for large slides. Allow space for temporary files and the final download.

## Sessions and storage

The browser communicates with a local Python process bound to 127.0.0.1. Use a trusted personal workstation. Browser requests must match the local origin. Each tab gets a random in-memory session key. The Python client uses HTTPS with certificate checks, CSRF tokens and a separate in-memory cookie jar. Passwords are used for sign-in only. The app does not write passwords or session cookies to disk or embed them in stories. Browser password managers are separate.

The app places temporary rendered tiles and the pending HTML under the system temporary directory in a folder starting with slideport-. Tiles are removed on completion or handled errors. Disconnect clears the local session and starts temporary file cleanup and best-effort OMERO logout. Idle sessions expire after 20 minutes outside active exports. Forced shutdown can leave temporary data. After closing the app, remove stale slideport- directories from the system temporary folder if necessary. Downloaded files remain until you delete them. Shared HTML has no access controls. Use approved storage for confidential images.

## Troubleshooting

- **Sign-in rejected** — Check the instance, VPN, group permissions and OMERO password. Ask your site whether JSON API sign-in is enabled. An institutional web login may have different credentials. Never disable TLS checks.
- **Redirect or unexpected HTML** — Use the canonical OMERO.web origin. The installation must expose the JSON API and WebGateway at the root. Sites requiring a proxy path or browser-only authentication need additional integration.
- **Missing image or 403** — Check that your account can view that ID on the selected site. Disconnect and sign in again if the session expired.
- **Tile or size error** — Try fewer channels or a lower resolution. Check source rendering ranges. Only JPEG responses with the expected grid dimensions are accepted. Partial exports are discarded.

## Verification with HMS image 1917571

Configuration 120759 contains 19 physical channels in 22 memberships. Default has 6 markers, Lymphocytes 5, Myeloid 4, Other 5 and the unnamed group 2. Only the 6 Default markers start on. Hoechst is included in the first four groups. The unnamed group holds AF1 and blank.

On the public HMS example, browser tests checked waypoint and dropdown navigation offline at 1/32 and 1/16 scale. All 22 memberships matched for order, color, range and visibility. The 114 JPEG tiles of the larger example matched their source downloads byte for byte. This verifies the saved settings and image transfer. It does not imply identical pixels to the PathViewer composite or preservation of original quantitative values.

To recheck an unmodified test story against the live public annotation, run the following from this folder. Substitute your downloaded file path. Only metadata is retrieved. The story stays local. A later change to the public annotation may cause a mismatch.

    python3 verify_1917571.py /path/to/story.html

Windows x64 package

    runtime\python.exe verify_1917571.py "C:\path\to\story.html"

## Development and references

Run **python3 -m unittest -v** for offline transport, conversion and loopback tests. Build the Windows package with **python3 bundle.py --runtime PATH_TO_PYTHON_EMBED_ZIP**. Running **python3 bundle.py** creates a source ZIP only.

- [OMERO.insight](https://github.com/ome/omero-insight) informed the server selection, credential handling and login error flow. See [LoginServiceImpl](https://github.com/ome/omero-insight/blob/master/src/main/java/org/openmicroscopy/shoola/env/data/login/LoginServiceImpl.java) and [UserCredentials](https://github.com/ome/omero-insight/blob/master/src/main/java/org/openmicroscopy/shoola/env/data/login/UserCredentials.java). Slideport uses HTTPS and needs no Java or Ice runtime.
- [OMERO JSON API](https://omero.readthedocs.io/en/stable/developers/json-api.html) supplies discovery, CSRF and session login. [OMERO.web](https://github.com/ome/omero-web) WebGateway supplies metadata and image rendering. [PathViewer API](https://omero.hms.harvard.edu/static/pathviewer/docs/api.html) documents image links.
- [Mosaic Viewer 2.5.0](https://github.com/jrlin1001/mosaic-viewer/tree/1512c54101bf62db71987072cbebc6cbedcb6b0d) supplies portable.py and the base for viewer.tpl. This independent package adds visibility handling and a Show group button to the embedded template. Reader notices are embedded in the template. The package contains no sample tissue data.
