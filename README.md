<h1 align="center">CMA — Composite Microstructure Analyzer</h1>

<p align="center">
  <strong>Quantitative optical microscopy and 2D stereology for fibre-reinforced composites</strong><br>
  Python · Image processing · Spatial statistics
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-1.2-333333" alt="Version 1.2">
  <img src="https://img.shields.io/badge/Python-3.11%2F3.12-333333" alt="Python 3.11 or 3.12">
  <img src="https://img.shields.io/badge/GUI-Tkinter-333333" alt="Tkinter desktop GUI">
  <img src="https://img.shields.io/badge/tests-14%20passed-333333" alt="14 automated tests passed">
</p>

<p align="center">
  <img src="docs/images/cma_gui.png" width="95%" alt="CMA desktop interface showing an optical micrograph, region of interest and analysis controls">
</p>

> Developed as part of an experimental study on composite manufacturing processes at the Faculty of Engineering, University of Porto (FEUP).

## Overview

CMA is a desktop application for the quantitative microstructural characterisation of fibre-reinforced composites using optical micrographs. It integrates spatial calibration, digital image segmentation, two-dimensional stereology and exploratory spatial statistics into a single interactive workflow.

The software was initially developed for the analysis of polished carbon-fibre/epoxy laminate cross-sections. Its purpose is to support reproducible image-based measurements, with user-controlled segmentation, transparent calibration and direct export of numerical data for scientific reporting.

## Main capabilities

| Module | Capabilities |
| :--- | :--- |
| Image acquisition | Loading and navigation of optical micrographs |
| Spatial calibration | Automatic scale-box detection, pixel-length measurement, scale-label recognition and manual verification |
| Region of interest | Rectangular ROI selection and exclusion of detected scale annotations |
| Image segmentation | Otsu and adaptive thresholding, intensity offset, optional illumination correction and minimum-object filtering |
| Stereology | Area, line and point fraction estimation |
| Fibre geometry | Watershed-based instance segmentation, equivalent diameter, circularity and eccentricity |
| Spatial statistics | Nearest-neighbour distances, Voronoi tessellation and local fibre concentration |
| Robustness analysis | Window-area convergence, threshold sensitivity and relative focus indicator |
| Reporting | JSON/CSV numerical results, PNG/SVG figures and segmentation masks |
| Responsiveness | Background analysis and export; stale results are discarded after changing the source or analysis settings |

## Analysis workflow

```mermaid
flowchart TD
    A["Optical micrograph"] --> B["Scale-bar detection"]
    B --> C["Spatial calibration and verification"]
    C --> D["Region of interest"]
    D --> E["Pre-processing and intensity segmentation"]
    E --> F["Binary fibre-candidate mask"]
    F --> G["Area, line and point estimators"]
    F --> H["Fibre-instance segmentation (transverse mode)"]
    H --> I["Fibre geometry and spatial statistics"]
    F --> J["Local concentration and sensitivity"]
    G --> K["Verification and export"]
    I --> K
    J --> K
```

### 1. Spatial calibration

The calibration module searches the lower-right region of the image for a bright rectangular annotation with a dark border. It measures the horizontal reference line in the original image coordinates and compares the embedded scale label with supported text templates.

<p align="center">
  <img src="docs/images/scale_detection.png" width="65%" alt="Detected scale-bar bounding box and measured reference line">
</p>

The spatial calibration factor is obtained from the known reference length and its measured pixel length:

$$
s=rac{L_{\mathrm{ref}}}{N_{\mathrm{px}}},
\qquad [s]=\mu\mathrm{m/px}.
$$

The detector does **not** infer the calibration from the filename. The recognised value and pixel length are editable, and the user must verify the calibration before treating the measurement as confirmed.

The current label recogniser supports the five reference values used by the experimental Olympus imaging system: 10, 20, 50, 100 and 200 µm. Unrecognised labels can be entered manually, and a separate two-endpoint calibration tool is available.

### 2. Image segmentation

The region of interest is converted to grayscale and segmented into a binary mask using global Otsu thresholding or adaptive thresholding. The user can adjust the intensity offset and remove small connected components, then inspect the segmented contour against the original micrograph.

| Original region of interest | Binary segmentation |
| :---: | :---: |
| <img src="examples/050x_06/figures/original_roi.png" width="380" alt="Original micrograph region"> | <img src="examples/050x_06/figures/binary_mask.png" width="380" alt="Binary candidate-fibre mask"> |
| **Segmentation overlay** | **Identified fibre geometry** |
| <img src="examples/050x_06/figures/segmentation_overlay.png" width="380" alt="Fibre boundaries overlaid on the micrograph"> | <img src="examples/050x_06/figures/fibre_geometry.png" width="380" alt="Individual segmented fibres and accepted centroids"> |

For approximately transverse fibre sections, a distance transform and marker-controlled watershed are used to separate adjacent fibre candidates. Geometric screening excludes objects that are unsuitable for diameter and centroid-based statistics. Rejected objects are not automatically removed from the area-fraction mask.

### 3. Stereology and fibre geometry

For a binary mask, the fibre-candidate area fraction is calculated as

$$
A_f=\frac{N_f}{N_{\mathrm{ROI}}},
$$

where $N_f$ denotes the number of pixels classified as fibre candidates and $N_{\mathrm{ROI}}$ denotes the number of pixels in the selected region.

The Delesse principle motivates the interpretation of area fraction as an estimate of volume fraction,

$$
V_f \approx A_f,
$$

provided that segmentation is reliable and the sampled sections and regions are representative. Line and point estimates are obtained from the same binary mask and provide complementary sampling estimates, rather than independent validation of the segmentation.

The equivalent diameter of an accepted fibre candidate is defined from its measured cross-sectional area $A_i$:

$$
d_{\mathrm{eq},i}=\sqrt{\frac{4A_i}{\pi}}.
$$

| Equivalent-diameter distribution | Nearest-neighbour distances |
| :---: | :---: |
| <img src="examples/050x_06/figures/diameter_distribution.png" width="380" alt="Equivalent fibre diameter histogram"> | <img src="examples/050x_06/figures/neighbour_distances.png" width="380" alt="First nearest-neighbour distance histogram"> |

### 4. Spatial distribution and robustness

Spatial variability is explored using a moving-window area-fraction map. Voronoi tessellation and nearest-neighbour statistics are evaluated from the accepted fibre centroids in transverse mode.

| Local fibre fraction | Voronoi tessellation |
| :---: | :---: |
| <img src="examples/050x_06/figures/local_fibre_fraction.png" width="380" alt="Spatial distribution of local fibre area fraction"> | <img src="examples/050x_06/figures/voronoi.png" width="380" alt="Voronoi diagram of accepted fibre centroids"> |
| **Area convergence** | **Threshold sensitivity** |
| <img src="examples/050x_06/figures/area_convergence.png" width="380" alt="Area fraction as a function of sampling-window area"> | <img src="examples/050x_06/figures/threshold_sensitivity.png" width="380" alt="Area-fraction response to threshold offset"> |

Window-area convergence characterises the distribution of local estimates at increasing observation scales. Threshold sensitivity quantifies the response of the segmented area fraction to variations in the intensity threshold. Neither is a comprehensive uncertainty estimate.

*Illustrations above are from the bundled exploratory analysis of `050x_06.webp` (v1.0); they demonstrate the outputs, not validated material properties.*

## Installation and execution

### Windows

Use Python 3.11 or 3.12 with Tcl/Tk support.

Open `start_windows.bat` in the application directory, or run the following commands in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\app.py
```

### Linux

```bash
bash start_linux.sh
```

A system installation of `python3-tk` may be required on Linux.

The graphical interface uses native Matplotlib typography. LaTeX is optional for figure export: when available and working, the export uses Palatino/newpx typography; otherwise, it falls back to native serif fonts.

## Quick start

1. Open a micrograph using **Open image**, or load a directory.
2. Inspect the automatically detected scale bar and confirm its value and pixel length. Select **Calibration verified** only after checking them.
3. Select a representative region with **Select ROI**, excluding scale annotations, mounting resin and preparation artefacts.
4. Choose **Transverse** for approximately transverse fibre cross-sections, or **Mixed / architecture** for sections containing mixed orientations.
5. Configure the segmentation settings and select **Run analysis**.
6. Inspect the mask, segmentation overlay and statistical outputs in **Result view**.
7. Select **Export CSV / PNG / SVG** to save the results.

Changing the image while an analysis runs does not allow the old result to overwrite the new source. A new analysis can start when the previous task finishes.

## Example numerical output

The bundled `050x_06` example contains the following **exploratory** values for a single ROI:

| Parameter | Example value |
| :--- | ---: |
| Area-based fibre-candidate fraction | 46.26% |
| Line-based fraction | 46.93% |
| Point-based fraction | 46.07% |
| Accepted fibre candidates | 86 |
| Mean equivalent diameter | 6.37 µm |
| Mean first-neighbour distance | 6.94 µm |

Source: [example summary](examples/050x_06/summary.json). The example was generated before manual calibration verification; it is not a validated estimate of the laminate-wide fibre volume fraction.

## Output and traceability

Depending on the chosen analysis mode, an export includes:

- `summary.json` and `summary.csv` — analysis settings, calibration, ROI coordinates and global measurements.
- `fibres.csv` — object geometry, acceptance criteria and spatial statistics.
- `convergence.csv` and `sensitivity.csv` — numerical robustness analysis.
- `line_samples.csv` and `profile.csv` — sampling and spatial-profile data.
- `mask.png` and `roi.png` — segmented image and analysed region.
- `labels.npy`, `local_fraction.npy` and `focus_indicator.npy` — numerical arrays, where applicable.
- `figures/` — PNG and SVG visualisations suitable for technical reports.

The exported CSV files can also be used to produce publication-quality figures in LaTeX/PGFPlots.

## Batch processing

```bash
python src/batch.py --input Micrografia --output results_batch --plots
```

The current batch workflow uses the bundled exploratory ROI presets, detects the calibration automatically and skips images without a valid preset or readable scale value. Results are exported per image; no pooled laminate estimate is produced automatically.

## Validation

The v1.2 release includes **14 automated tests**, covering synthetic fibre segmentation, area-fraction estimators, calibration, export, background-task handling and filesystem-independent project paths.

For the supplied micrographs, automatic calibration identified all eleven scale labels and measured a reference-line length of 136 px in each original image.

| Objective magnification | Scale length | Detected pixel length | Calibration (µm/px) |
| ---: | ---: | ---: | ---: |
| 5× | 200 µm | 136 px | 1.470588 |
| 10× | 100 µm | 136 px | 0.735294 |
| 20× | 50 µm | 136 px | 0.367647 |
| 50× | 20 µm | 136 px | 0.147059 |
| 100× | 10 µm | 136 px | 0.073529 |

Run the automated test suite:

```bash
python -m unittest discover -s tests -v
```

See [calibration validation data](tests/calibration_validation.csv) and [test results](tests/test_results.txt). These tests establish software behaviour on the supplied data; they do not establish metrological traceability or physical measurement accuracy.

## Repository structure

```text
.
├── src/
│   ├── app.py              # Tkinter graphical interface
│   ├── analysis_core.py    # Segmentation, stereology and statistics
│   ├── calibration.py      # Scale-bar detection and recognition
│   ├── scale_templates.npz # Supported scale-label templates
│   ├── plots.py            # Scientific visualisation and figure export
│   ├── jobs.py             # Background analysis and export
│   ├── presets.py          # Exploratory ROI presets
│   └── batch.py            # Batch-processing entry point
├── docs/
│   └── images/             # README screenshots
├── examples/               # Example analysis outputs
├── Micrografia/             # Experimental micrographs
├── tests/                  # Automated tests and validation data
├── .gitignore
├── README.md
├── requirements.txt
├── start_windows.bat
└── start_linux.sh
```

The root directory contains the project entry points, documentation and data. Implementation files and the scale-label template are kept together in `src/`. Launchers establish the project directory; the GUI and default batch input paths resolve independently of the current working directory.

### Updating from v1.1

Back up any local changes before updating. Copy the v1.2 project files into the repository, preserving your existing screenshots under `docs/images/` and any experimental results. Once the new files in `src/` are present, remove these obsolete **root-level** implementation files: `app.py`, `analysis_core.py`, `calibration.py`, `jobs.py`, `plots.py`, `presets.py`, `batch.py` and `scale_templates.npz`.

The launch command is now `python src/app.py`. The updated start scripts handle this automatically. If Python cache files were previously committed, remove them from Git tracking; the included `.gitignore` prevents them from being committed again.

Version 1.2 changes the project organisation and path handling, not the experimental measurement algorithms.

## Scientific limitations

- Optical-intensity segmentation identifies candidate fibre pixels; it does not determine chemical composition or distinguish matrix from voids automatically.
- Area, line and point estimators share the same segmentation errors.
- Fibre-centroid and diameter statistics require suitable transverse cross-sections and may be biased by detection and geometric-screening criteria.
- Local-window quantiles are not confidence intervals for the global mean; overlapping windows and micrographs are not independent.
- Scale recognition is specialised to the supported label format and requires visual verification.
- CMA is a research and educational tool, not a certified metrology system.

## Technology

Python, Tkinter, NumPy, SciPy, scikit-image, Pillow and Matplotlib.

---

<p align="center">
  <strong>Composite Microstructure Analyzer</strong><br>
  Experimental microstructural characterisation · FEUP
</p>

<!--
README image setup:
  Add docs/images/cma_gui.png: a full screenshot of the CMA interface.
  Add docs/images/scale_detection.png: a cropped screenshot showing the
  detected scale box, reference line and calibration fields.
  The remaining image paths refer to the examples already included with CMA.
  Place this README at the repository root, next to src/.
-->
