# Slideport 1.5 · Microscopy image and story converter

Convert microscopy images, whole-slide scans and existing stories into portable Mosaic HTML. Run Slideport on your computer. Recipients can open a finished story offline in Chrome or Edge without installing anything. The included Mosaic Viewer 2.6.0 supports interactive channels, waypoints and annotations.

**[Batch conversion instructions](#batch-convert-a-folder)** · **[Download Windows x64](https://github.com/jrlin1001/slideport/releases/download/v1.5/Slideport-1.5-Win64.zip)** · [Collaborator instructions](https://github.com/jrlin1001/slideport/releases/download/v1.5/Slideport-1.5-Quickstart.txt) · [Release notes](https://github.com/jrlin1001/slideport/releases/tag/v1.5)

## Illustrated conversion tutorial

**[Watch the 2:40 Slideport tour](https://jrlin1001.github.io/slideport/#tour)** · [Download MP4](https://jrlin1001.github.io/slideport/tour/slideport.mp4) · [Read the steps](https://jrlin1001.github.io/slideport/tour/steps.txt)

Follow the public HMS PathViewer example (1604831) from import to ROI verification, fetch a small offline copy of the XT344 Minerva story, and batch convert a folder of local images. The eight chapters include a CSV report and a repeat run that skips existing outputs.

[Choose your source in the Slideport 1.5 tutorial](https://jrlin1001.github.io/slideport/).

- [Batch conversion](https://jrlin1001.github.io/slideport/#batch) shows how to convert subfolders, skip existing stories, resume and review the CSV report.
- [Local files](https://jrlin1001.github.io/slideport/#local) covers OME-TIFF, PNG, JPEG and WebP.
- [Whole-slide images](https://jrlin1001.github.io/slideport/#slides) covers SVS, QPTIFF and VSI, including companion folders.
- [Import folder](https://jrlin1001.github.io/slideport/#folders) shows how to find files and exhibits in nested directories.
- [Minerva](https://jrlin1001.github.io/slideport/#minerva) walks through XT344 and local story imports.
- [Annotated regions · 1604831](https://jrlin1001.github.io/slideport/#roi) shows how to include three rectangles, review the import report and check the original ROI IDs offline.
- [PathViewer groups · 1917571](https://jrlin1001.github.io/slideport/#channels) shows how to preserve five waypoints and reveal markers that were saved with visibility off.

The tutorial runs in a web browser. Conversion runs in the local Slideport app. To read the guide offline, open [docs/index.html](docs/index.html) in an extracted source checkout and keep its assets alongside it.

## Launch

- **Windows x64 package** — Extract the ZIP first, then double-click **Start Slideport.cmd**. The package includes the Windows embedded Python runtime and its license.
- **Source package** — From the extracted folder, run **python3 app.py** on macOS or Linux, or **py -3 app.py** on Windows. Use Python 3.10 or newer with HTTPS support. For optional scanner support, use 64-bit Python 3.12 and run `python -m pip install -r requirements-slides.txt`. The other imports need no Python packages.
- Keep the launcher running until the browser finishes downloading. Use the printed loopback URL if the browser did not open. The port changes each launch. Opening the static HTML directly will not start a service.

## Batch convert a folder

Use Slideport 1.5 in desktop Chrome or Edge. Launch the app, then follow these steps.

1. Choose **Batch convert → Choose input folder**. Select the top-level folder. Slideport scans its subfolders and displays the image count and an example output path.
2. Click **Choose output folder**. Select a writable destination and allow the browser to save files there. Use a separate project folder for each batch.
3. Select **Convert all** and keep the tab and launcher open. Slideport writes one self-contained Mosaic HTML per image. For example, `Study/Block A/slide.ome.tiff` becomes `Block A/slide.ome.tiff.html` under the destination. Keeping the extension distinguishes files such as `slide.png` and `slide.svs`.
4. Check the saved, skipped and failed counts. **Save CSV report** records every input, output, status and message. Review this file before sharing it, since relative paths can include identifiers. Open a saved story offline and check the colors, channels and calibration.

To convert a subset, choose **Import folder**, filter by path or name, and select **Batch convert**. The full filtered set is included even if only the first 100 entries are visible.

**Resume safely.** Choose **Stop after current** to finish the active image and leave the rest for later. Rerun against the same destination to skip existing outputs. Skips are based on output paths, with no comparison to the original image. Choose a new destination to regenerate changed files. A failed image is reported and the batch continues.

**Automatic settings.** Each PNG, JPEG or WebP is a separate story. OME-TIFF and multichannel scanner data use per-image 1st and 99.9th percentile display limits and groups of up to four channels. Large OME images and scanner slides are reduced to fit the viewer limits below. Scanner imports use the first scene, Z and time point. OME-TIFF uses the first series and requires a single Z and time point. Check the report for downsampling and missing calibration. Use individual conversion to customize the region, scene, markers or contrast.

**Scope.** Supported image candidates include OME-TIFF, SVS, QPTIFF, VSI, PNG, JPEG and WebP. The reader checks TIFF metadata and reports incompatible files. Keep Olympus ETS folders beside the VSI file. Hidden paths, Minerva exhibit tiles, story archives and existing HTML stories are excluded. Continue to use individual import for Minerva exhibits, ZIPs and server links.

## Import without an OMERO account

Choose a source on the start screen. Use Chrome or Edge for folder selection. Slideport uses the Minerva, OME-TIFF and contrast tools embedded in Mosaic Viewer 2.6.0. There is no separate Mosaic installation.

| Source | Steps |
| --- | --- |
| Minerva URL | Choose **Minerva story**, paste the full public HTTPS link including its view, then **Fetch story**. Review the title, layer count, tile host and warnings. **Stream story** needs connectivity. For portable HTML choose **Make offline copy**, a resolution and **Download tiles**. |
| Published Minerva on disk | Choose **Import folder** and select the parent of the exhibit and its tiles. The importer looks for `exhibit.json` or embedded configuration in `index.html` with local relative tile paths. Alternatively choose **Minerva story → Open ZIP** for one exhibit.json and its tiles. Review warnings and choose **Open in Mosaic**. |
| Minerva Author | Select **Minerva Author**, then supply both the project JSON and the matching original OME-TIFF. |
| OME-TIFF | Choose **Local files → Choose files**. Select markers, set labels and colors, check the pixel size, and optionally open **Region and contrast** or **Preview histogram**. Select **Create story**. |
| SVS, VSI, QPTIFF | Select a file or folder, pick a scene and review the pixel region, Z and time (zero-based). Use **Downsample by** 1 for full resolution. Click **Continue** and check calibration and colors before **Create story**. |
| PNG, JPEG, WebP | Select one image, or choose several same-sized registered images and **Combine as aligned channels**. Enter the pixel size if known. |

**Import folder** searches subfolders and lists matching sources. Filter by path or name. Open one image or exhibit at a time. After saving, use **Open** to return to the selection, or **Clear selection** to release the list. Use **Batch convert** for all matching images. Select the parent containing both `slide.vsi` and `_slide_/stackN/*.ets` for Olympus data. Preserve their original names and layout.

**Save as → Single HTML** embeds up to 500 MB of display tiles. **ZIP package** supports up to 1 GB and fewer than 65,000 tiles. Test the result offline. Keep original slides for measurement or analysis. Rendered stories can be cropped, downsampled and contrast-adjusted. Review hidden layers, metadata and titles before sharing.

### Limits and troubleshooting

- Minerva needs a single-image exhibit. Linked plots, masks and audio are omitted. The browser fetches public hosts directly. If blocked by CORS, use the original link with the saved HTML/JSON option when tiles remain accessible, or supply a complete local folder or archive. An HTML link alone does not contain the image tiles.
- The browser reads single-file OME-TIFF with unsigned 8- or 16-bit grayscale planes, one Z and time point and supported TIFF compression. Use the first image series. A plain TIFF without OME metadata needs conversion first.
- The [SlideIO](https://github.com/Booritas/slideio) reader handles scanner-specific layouts supported by its SVS, VSI and QPTIFF drivers. Only open trusted slides. Unsigned 8- and 16-bit channels are supported. Use **Keep RGB colors** for three-channel 8-bit brightfield images and leave it off for independent markers. Verify channel identities and spacing. Vendor annotations, ICC calibration, native display presets and additional planes are not imported. Real Olympus companion-file data still needs validation.
- Slideport suggests a reduction to fit 32 megapixels per plane and 128 megapixels total. RGB images also have a 16,000 px per-side limit. For more detail, crop a region in source pixels and reduce the factor. If a scanner variant is unsupported, export planar OME-TIFF first.
- Folder discovery happens in the browser. Only a selected vendor slide and its matched companions are copied to the local launcher (up to 64 GiB per selection). Allow space for this copy plus at least 512 MiB. Temporary `slideport-image-` directories are cleared after rendering, cancellation of the settings dialog, 20 minutes idle or normal shutdown. Closing a tab during processing may leave a job to finish or expire. The launcher uses a separate reader process with a 10-minute timeout per operation.


## Connect and export

1. Choose the OMERO.web HTTPS server. Choose **Public access** for public images or **Sign in** for an OMERO account. Sign-in checks available OMERO instances. Select the correct instance if the site lists several. Use an approved temporary password when your site offers one. This app cannot complete interactive SSO or MFA challenges.
2. Paste a single image link or numeric ID. For the built-in test, click **PathViewer example** to fill in [HMS image 1917571](https://omero.hms.harvard.edu/pathviewer/viewer/#?slide=1917571&q_dataset=23166&tabs=VD&cgs=120759&x=18916&y=16110&t=0&z=0&zoom=5.676&rotate=0). Click **Load image**.
3. Review the server thumbnail and pixel dimensions. Choose an output resolution and, for multidimensional images, a single Z plane and time point. Plane numbers in the interface start at 1. The app suggests a size based on channel count and image dimensions. The default for 1917571 is 1,182 × 1,006. Select 2,364 × 2,013 for the larger example.
4. Check the saved groups before adjusting colors, intensity windows, names and visibility. **Include** keeps a marker in that group, and **On** sets its initial visibility. **Active** retains only initially active members. **All** restores inclusion for every row. These buttons act across all groups even if the table is filtered. **Restore saved** resets all membership edits for the selected set.
5. Review **Annotations**. Uncheck **Include** to export without annotations. Check the report for any missing or approximated shapes.
6. Click **Create Mosaic HTML** and wait for all tiles to finish. **Cancel export** stops after in-flight requests finish. Download the file before starting another export, loading another image, refreshing or disconnecting. The browser chooses the destination and handles filename conflicts.
7. Open the downloaded HTML in a recent Chrome or Edge browser. Turn off networking to verify portability. Use Mosaic's built-in tools to refine the story. Disconnect in Slideport, then stop the launcher with Ctrl+C.

## Upgrade an existing Slideport story

1. Launch Slideport. Before connecting, choose **Upgrade existing Slideport HTML** and select an original embedded HTML export. No OMERO account or connection is needed.
2. Open the new **-Slideport-1.3.html** copy. Verify your groups and annotations before distributing it. The browser reads the selected file locally and reuses its original embedded tile blocks. It does not run scripts from the selected file.
3. Keep the original. The upgrade reads saved HTML content only. Save any browser-local changes into a copy using the old viewer first. An upgrade cannot recover IDs, descriptions or vertices already discarded by another editor.

Use Slideport for this upgrade. A generic Mosaic 2.6 viewer does not understand the older Slideport vector format or all PathViewer visibility settings. The embedded viewer in new Slideport exports also supports **Open → Upgrade Mosaic HTML**.

## Count, measure and flip in the exported viewer

- **D** adds points until **Esc**. Choose a layer and category before clicking. In **ROIs**, expand the count to export a summary CSV. Totals include hidden points on this waypoint. Repeated marks in separate waypoints are separate entries.
- **I** measures a straight line. **T** traces an open path. Click each bend and press **Enter** to finish. Use **G** to drag a vertex or segment and **V** to pan. Set numbering, marker style, width and arrowheads in **Point and line options**.
- Check calibration in **Studio**. Distances sum the path segments and use µm or mm when calibrated, otherwise viewer pixels. The export accounts for downsampling. The preview is compressed and may be reduced in resolution.
- Set **Flip horizontally** or **Flip vertically** when creating a story, or press **Shift+H** or **Shift+V** inside the viewer. Flips follow screen axes after rotation. **Shift+0** resets orientation. Use the rotation panel to save orientation only or apply it across all waypoints. Use the Story pencil to save annotations too.
- Use **Save as → Single HTML** to carry source metadata, labels, rendering and new marks together. CSV and GeoJSON exchange geometry in the original image coordinate system. External software may discard styles and custom fields.

## Import and review ROIs

Slideport reads the image's vector annotations on **Load image**. It first requests the paginated OMERO JSON ROI list. If that fails, it tries WebGateway with the same session. An unavailable lookup is distinct from an empty result. Image export remains available either way.

- **Include** is checked when supported shapes are found. Keep it checked to embed geometry, source IDs, available labels, names, descriptions, categories and style. Review sensitive text before sharing. Uncheck it to omit the ROI payload and report from the HTML. Hiding a layer only changes visibility.
- **Group layers by** defaults to category. Choose one OMERO layer or group by author. Author names are excluded by default. Grouping by author turns them on. Missing names use the ROI ID, missing categories use Unclassified, and missing authors use Unassigned in the author filter. WebGateway can omit channel restrictions and descriptive fields.
- **Review import issues** lists unreadable records, unsupported types and approximations. The final report counts source shapes separately from waypoint copies. It shows up to 100 messages. A single ROI can contain multiple shapes. Each shape becomes a separate mark with the original ROI and shape IDs.
- **ROIs** in the downloaded story lets you locate, rename, recategorize or remove marks. Expand a source ID to edit its label and description. **Layers** filters by layer, category and author. Choose **Save as → Single HTML** with **Update this waypoint** checked before leaving an edited view. Changes apply to that waypoint's copy. OMERO stays unchanged.

| Source | In the standalone HTML |
| --- | --- |
| Rectangle, ellipse, polygon | Mosaic area ROI. Rotated or sheared rectangles become polygons. Rotated or sheared ellipses use 128 polygon vertices and generate a warning. |
| Point, line, polyline | Native Mosaic paths. Source IDs, labels, descriptions and style fields remain attached in the HTML. Start and end arrowheads are preserved. Geometry can be exported in CSV, GeoJSON and QuPath GeoJSON. |
| Label | Slideport text annotation. Kept in the HTML and excluded from coordinate exchange. Typography may differ from OMERO. |
| Raster mask, unknown type, invalid geometry | Skipped and reported. Separate analysis tables, files, custom XML and other non-shape annotations are outside the import. |

The importer applies the source affine transform, then divides both coordinates by the output height times the downsample factor. This matches Mosaic's image-height convention and preserves the original pixel frame for coordinate export. A shape with a Z or T restriction must match the selected plane. Channel-specific marks go to waypoints containing that channel, even if the channel starts hidden. Unrestricted marks go to every waypoint. Turning a channel on or off does not hide its marks.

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

## Slideport 1.3 verification

The public HMS examples were tested through the local browser app in Chromium. For each image, checks covered a new export, a local upgrade of a 1.2 export, and an offline save and reopen with new marks and flips.

| Image | Configuration | Checks |
| --- | --- | --- |
| 1604831 | 54604 at 1/8 | Three RGB memberships, three rectangle ROI and shape IDs, coordinates, colors, stroke widths, fill and opacity. All 75 JPEG tiles matched the source downloads. |
| 1917571 | 120759 at 1/16 | Five channel groups, 19 channels and 22 memberships. Names, order, display windows, colors and visibility matched, including the groups with every marker off. All 114 JPEG tiles matched. The public ROI endpoint returned an empty list. |

For point, line, polyline and label coverage, run **python viewer_smoke.py** after installing Playwright and Chromium in a development environment. This optional test uses synthetic data and verifies migration, source metadata, calibrated distances, coordinate exchange, flips, group visibility and offline re-saving. End users do not need Playwright.

## Development and references

Run **python3 -m unittest -v** for offline transport, conversion and loopback tests. Running **python3 bundle.py** creates a source ZIP. For browser tests install the reader requirements, Playwright and Chromium, then run `python import_smoke.py` and `python viewer_smoke.py`. The import tests cover nested folders, ZIP, a simulated Minerva host, synthetic SVS and QPTIFF, OME-TIFF, the VSI TIFF fallback, and offline reopening. The batch test redirects the OS folder picker to Chromium’s private test storage and exercises real file handles, nested paths, damaged input, skipped outputs, CSV reporting, stopping and restarting.

For the standalone Windows build, place the official CPython 3.14.3 x64 embeddable ZIP in a directory named `build`. Download the wheels below. The bundler checks the runtime and wheel hashes, and includes the wheel licenses in the runtime directory.

```sh
python -m pip download --only-binary=:all: --platform win_amd64 --python-version 314 -d build slideio==2.11.0 numpy==2.6.0 tifffile==2026.12.12 Pillow==13.0.0
python bundle.py --runtime build/python-3.14.3-embed-amd64.zip
```

The OMERO story schema and legacy upgrade suffix remain at 1.3 for compatibility.

- [OMERO.insight](https://github.com/ome/omero-insight) informed the server selection, credential handling and login error flow. See [LoginServiceImpl](https://github.com/ome/omero-insight/blob/master/src/main/java/org/openmicroscopy/shoola/env/data/login/LoginServiceImpl.java) and [UserCredentials](https://github.com/ome/omero-insight/blob/master/src/main/java/org/openmicroscopy/shoola/env/data/login/UserCredentials.java). Slideport uses HTTPS and needs no Java or Ice runtime.
- [OMERO JSON API](https://omero.readthedocs.io/en/stable/developers/json-api.html) supplies discovery, CSRF and session login. [OMERO.web](https://github.com/ome/omero-web) WebGateway supplies metadata and image rendering. [PathViewer API](https://omero.hms.harvard.edu/static/pathviewer/docs/api.html) documents image links.
- [Mosaic Viewer 2.6.0](https://github.com/jrlin1001/mosaic-viewer/tree/v2.6.0) supplies portable.py and the base for viewer.tpl. This independent package adds vector ROI rendering, annotation metadata editing, visibility handling and a Show group button to the embedded template. Reader notices are embedded in the template. The package contains no sample tissue data.
