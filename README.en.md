# Cyanotype Studio 2.2.0-beta.1 · English (AI-translated)

[中文](README.md) · Windows x64 · [CC BY-SA 3.0](LICENSE)

Create digital negatives using a cyanotype you exposed yourself. Unzip the English Windows package and run CyanotypeStudio-EN.exe. This portable build is unsigned. Processing stays local. The original Chinese chart labels and geometry are retained for recognition.

## Experimental · Single curve for film stacks

Load one- and two-film prints, and optionally a three-film print. Select **Single curve (experimental)**. This option is off by default. The graph plots relative print density D against equivalent K. Green shading marks the range above 100%. Hover to read the individual film coverages. Increased UV blocking makes the print lighter, so D falls toward the right.

**Full stack K** assigns 100–200% to the measured all-K100 endpoint, initially 200%. At 150% both films in a pair still reach K100. All three films in a triple stack also reach K100. Even 100% retains every layer and the full measured white. **Start K** controls where masks begin, initially 70%. The second film catches up with the base before the third starts. Clear the checkbox to restore the original controls.

The setting changes the intermediate fit and separations. Available contrast depends on the measured prints. Unequal coverages are estimated from equal-ink charts. Test a small wedge first. The graph, films, PDF and positive PNG use one shared response.

## 2.1.1 Fix · Film stacking controls (AI-translated)

Compare measured points and fitted density curves for all layers below the preview. Hover over a K value to read each density against the brightest measured K100. Adjust brightness and contrast once before generating the base and masks. Selecting new originals resets both controls.

Lamp correction uses the one-film exposure map once for the entire stack. Choose measured or centered, strength and rotation. Proof shows the uniform light target. Select Lamp proof to preview and export a PNG with estimated residual unevenness. Other views export the uniform estimate.

## 2.1 · Size & printer and positive proofs

After selecting originals, open **Size & printer**. Read a Windows printer or open its printing preferences to import the sheet, orientation and hardware margins. These are session settings. No print jobs are sent or system defaults changed. Match the paper and orientation when printing, and use 100% scale.

- Specify physical width, height or percentage. Aspect ratio is locked. Fit may enlarge an image, while Shrink only preserves smaller originals. The first page is diagrammed and each page is sized independently. The image can turn 90° to fit.
- Choose A4 two-up for two 210 × 148.5 mm panels per sheet. Printable image size excludes margins and registration space. Standard mode can repeat one original twice or place consecutive pages. Stacked film pages flow in order. Cut along the dashed line and group by page number. An odd last slot remains blank. Disable further driver imposition. Two-up requires PDF. TIFF records image size using resolution metadata without a paper canvas.
- Proof PNG applies the calibration colour lookup table to each full-resolution positive original. Standard mode uses the uniform print estimate with tone adjustments. Film stacking estimates colour from measured ramps and local masks. No mirroring, registration marks, scaling to sheet or imposition is applied. Images keep source pixels, PDF pages render at the selected dpi. Proofs are sRGB estimates.

## Film stacking · 2.0 (AI-translated)

Choose Standard or Film stacking at startup. Each workspace retains its own files when switching. Stacking uses K only. Standard mode also supports CMYK.

Print the first two pages of the [A4 registration chart](targets/Stack-K101-A4.pdf) at actual size on separate films. Print page three for a three-film stack. Keep the margins. Each sheet carries an identical A5 K wedge. Expose separate sheets of coated paper under film 1, films 1+2 and optionally films 1+2+3. Keep illumination, exposure and processing consistent. Allow the prints to stabilize.

Use fixed scan settings or lock phone exposure and white balance. Crop to the central A5 marks with K0 visible. Import print photos, scanned PDF first pages or saved K-only JSON profiles in order. Standard mode can prepare profiles with white-field correction, manual alignment or sample edits. Click each name to review samples. Fitted K100 luminance should rise with each added film. Check exposure and order if it does not. Remove a third film with no gain.

Select positive originals. The base retains the single-film curve and lamp settings. Masks add no image ink at or below Start K (default 70%). Raise it to narrow the mask. Strength starts at 100%. Light sharpening is optional. Preview shows the first page. White indicates zero ink. Film carriers still block some light.

K0 estimates the clear-carrier shift. The measured equal-ink curves and K100 gain guide the local masks. The first mask is used before the second. Unequal ink coverage is interpolated and needs a test print. Ink saturation, scattering and paper limit actual whiteness.

The output PDF groups each page as BASE, MASK 1 and optionally MASK 2. A4 fit reserves 15 mm margins without enlarging. Match image with Actual size adds at least 15 mm on every side and may need larger media. Print single-sided at 100% with inversion and auto enhancements disabled. Check the 20 mm scale on each film. Place BASE closest to paper. Match triangles and diagonal crosses, then check concentric rings at the other corners. Offset bars identify each layer. Tape one edge and shield the marks during exposure.

## Separate A5 CMYK chart

Select a 101-step K profile, then Add A5 CMYK. Open a cropped print of the A5 CMYK chart. Verify the dots, combine, then use the trial mix or print a mixed chart. Save the new profile. The original K profile remains available.

## Brightness and contrast

Brightness and contrast apply to every page before inversion. Use +/− for single steps or Reset to restore both. New originals start at zero. Calibration is unchanged.

## Calibrate
Print targets/K-A5-1pct.pdf at actual size on film. Expose, wash and allow the print to stabilize. Scan in color at 300 dpi without automatic corrections. Use Open chart and check that dots land at patch centers. For manual alignment click K100, K91, K10, K1, then the isolated K0. Select multiple scans for separate profiles. Save all writes individual JSON files. Select one profile for the current batch.

## Phone
Print targets/A4-White-Field.pdf landscape on matte white paper. Lock the phone overhead with fixed exposure, white balance and focus. Disable flash and HDR. Capture the blank sheet, then place the A5 print within the corner marks and shoot again. Include every marker. Choose Phone and select the blank first, then matching print photos.

## Edit points
Click a sample or choose Edit points. Orange flags possible outliers. Use Ctrl or Shift for multiple selections. Exclude skips samples and interpolates gaps. Keep good endpoints, as missing ends use the nearest valid value. Double-click to enter linear luminance Y before correction (0–1). Restore returns original readings. Apply edits and save. Reopening a scan measures it again. Density is estimated as −log10(Y / fitted white).

## Lamp correction
Base correction normalizes chart readings using blue gaps. Lamp correction changes the film itself. Dark areas on the map receive more blocking ink. Choose Centered for repeatable center hotspots. Zero disables correction. Auto rotates the landscape map clockwise by 90 degrees for portrait pages. Match position, paper size and lamp distance. Glare and coating can bias the estimate. Test strips first. Clear film cannot increase exposure at weak edges.

## CMYK mix
Use targets/CMYK-K-A4.pdf or crop a print of targets/CMYK-A5-5pct.pdf. The latter measures 21 steps per ink. Open CMYK mix and check the film ink limit. Single inks only estimate overprints. Create chart, print at actual size, expose and import again with the bottom code intact. Verify Measured CMYK and the recipe. Preserve separations in the print driver.

## Export
Choose positive originals. Relative colorimetric maps linear luminance with black point compensation. Perceptual distributes tones by L*. Print proof estimates uniform light. Lamp proof includes estimated residual unevenness. Negative shows film coverage. Mirror for contact orientation if needed. Preview covers the first page only. Export creates raster PDF or individual TIFF pages. Print at actual size with no further inversion.

## Build and license
Install Python 3.12 with Tk and run pip install -r requirements-build.txt from the repository root. Run python en/studio.py or change into en and run python -m PyInstaller --noconfirm CyanotypeStudio-EN.spec. Run the executable with --verify for a self-test.

Original work by Cyanotype Studio contributors under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Retain attribution, identify changes and share adaptations alike. See [third-party notices](docs/Third-party-notices.zip).

## Main contributors

- [@frank19776](https://github.com/frank19776) — Project lead, process design and print testing
- OpenAI ChatGPT (Codex) — AI assistant for implementation, automated tests, documentation and English translation
- DeepSeek — AI assistant that helped refine some initial ideas from the project lead
