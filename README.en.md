# Cyanotype Studio 1.6.0 · English (AI-translated)

[中文](README.md) · Windows x64 · [CC BY-SA 3.0](LICENSE)

Create digital negatives using a cyanotype you exposed yourself. Unzip the English Windows package and run CyanotypeStudio-EN.exe. This portable build is unsigned. Processing stays local. The original Chinese chart labels and geometry are retained for recognition.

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
