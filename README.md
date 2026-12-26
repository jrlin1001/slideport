# Slideport 1.2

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
5. Review **Annotations**. Uncheck **Include** to export without annotations. Check the report for any missing or approximated shapes.
6. Click **Create Mosaic HTML** and wait for all tiles to finish. **Cancel export** stops after in-flight requests finish. Download the file before starting another export, loading another image, refreshing or disconnecting. The browser chooses the destination and handles filename conflicts.
7. Open the downloaded HTML in a recent Chrome or Edge browser. Turn off networking to verify portability. Use Mosaic's built-in tools to refine the story. Disconnect in Slideport, then stop the launcher with Ctrl+C.

## Import and review ROIs

Slideport reads the image's vector annotations on **Load image**. It first requests the paginated OMERO JSON ROI list. If that fails, it tries WebGateway with the same session. An unavailable lookup is distinct from an empty result. Image export remains available either way.

- **Include** is checked when supported shapes are found. Keep it checked to embed geometry, source IDs, available labels, names, descriptions, categories and style. Review sensitive text before sharing. Uncheck it to omit the ROI payload and report from the HTML. Hiding a layer only changes visibility.
- **Group layers by** defaults to category. Choose one OMERO layer or group by author. Author names are excluded by default. Grouping by author turns them on. Missing names use the ROI ID, missing categories use Unclassified, and missing authors use Unassigned in the author filter. WebGateway can omit channel restrictions and descriptive fields.
- **Review import issues** lists unreadable records, unsupported types and approximations. The final report counts source shapes separately from waypoint copies. It shows up to 100 messages. A single ROI can contain multiple shapes. Each shape becomes a separate mark with the original ROI and shape IDs.
- **ROIs** in the downloaded story lets you locate, rename, recategorize or remove marks. Expand a source ID to edit its label and description. **Layers** filters by layer, category and author. Choose **Save as → Single HTML** with **Update this waypoint** checked before leaving an edited view. Changes apply to that waypoint's copy. OMERO stays unchanged.

| Source | In the standalone HTML |
| --- | --- |
| Rectangle, ellipse, polygon | Mosaic area ROI. Rotated or sheared rectangles become polygons. Rotated or sheared ellipses use 128 polygon vertices and generate a warning. |
| Point, label, line, arrow, polyline | Embedded Slideport viewer vectors. Marker size and typography can differ. CSV and GeoJSON exports include area ROIs only. Other viewers may display these vectors differently. |
| Raster mask, unknown type, invalid geometry | Skipped and reported. Separate analysis tables, files, custom XML and other non-shape annotations are outside the import. |

The importer applies the source affine transform, then divides both coordinates by the output height times the downsample factor. This matches Mosaic's image-height convention and preserves the original pixel frame for area export. A shape with a Z or T restriction must match the selected plane. Channel-specific marks go to waypoints containing that channel, even if the channel starts hidden. Unrestricted marks go to every waypoint. Turning a channel on or off does not hide its marks.

Large imports are limited to 10,000 ROIs and shapes, 200,000 vertices and an 8 MiB story settings area. Repeated waypoint copies count toward the settings size. Reduce the number of groups or exclude annotations if the export is too large.

## Verify the annotated HMS example

Choose **Public access → ROI example · 1604831 → Load image**. The example selects [HMS image 1604831, group set 54604](https://omero.hms.harvard.edu/pathviewer/viewer/#?slide=1604831&q_dataset=17116&cgs=54604). With the default 1/8 resolution, the exported story is 4,351 × 4,169 pixels with three RGB channels and 75 tiles. The public WebGateway response at testing contained three unnamed blue rectangles, IDs 159890, 159891 and 159892. Open **Layers** and toggle **Unclassified** to compare the tissue with and without the overlays.

To compare the unedited HTML against the public ROI IDs, shape IDs, coordinates and styles, run the command below. It also checks the saved RGB group against the expected settings. It reads the story locally and requests public metadata only. If HMS changes the annotations, the verification can fail.

    python3 verify_1604831.py /path/to/story.html

On Windows, run this from the extracted Slideport folder.

    runtime\python.exe verify_1604831.py "C:\path\to\story.html"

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
- The saved group settings, Z/T selection and rendering ranges are distinct from the camera. Output fits the full field. Link zoom, position, rotation, layouts and projections are excluded. The thumbnail shows the server view. Inverted, nonlinear and LUT-based displays may differ from the source. Slideport warns when such settings are detected.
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
- [Mosaic Viewer 2.5.0](https://github.com/jrlin1001/mosaic-viewer/tree/1512c54101bf62db71987072cbebc6cbedcb6b0d) supplies portable.py and the base for viewer.tpl. This independent package adds vector ROI rendering, annotation metadata editing, visibility handling and a Show group button to the embedded template. Reader notices are embedded in the template. The package contains no sample tissue data.
