# Seamline

Reassemble a torn paper note from one overhead photo. Seamline detects paper fragments, proposes matching edges, and shows the assembly step by step. Tesseract OCR can turn the assembled image into text. You can move and rotate any piece by hand if a proposed match is wrong.

Seamline is a local Python prototype. It does not send photos to an API, use an LLM, or generate missing paper. The separate [ChatGPT prompt](CHATGPT_PROMPT.md) is an alternative way to try the task.

![Six-piece printed test: input photo, automatic assembly, and OCR transcript](examples/preview.jpg)

## Windows quick start

### 1. Install Python and Tesseract OCR

- Install [Python for Windows](https://www.python.org/downloads/windows/). Python 3.11 or 3.12 is recommended. Keep Tkinter and the `py` launcher enabled if your installer offers them.
- Install **Tesseract OCR** to get a text transcript. The [Tesseract installation guide](https://tesseract-ocr.github.io/tessdoc/Installation.html) points Windows users to the [University Library Mannheim installer](https://github.com/UB-Mannheim/tesseract/wiki). Include or verify the **English** language data (`eng`).
- If it is on PATH, run `tesseract --version` and `tesseract --list-langs` in a new PowerShell window. Look for `eng`. Seamline also checks the standard Windows folder, so you can verify with **Check OCR** in the app even if the command is not on PATH. If you installed it somewhere else, set `SEAMLINE_TESSERACT` to the full executable path before launching:

  ```powershell
  $env:SEAMLINE_TESSERACT = "C:\Path\To\Tesseract-OCR\tesseract.exe"
  .\Seamline.cmd
  ```

If Tesseract is missing, the app can still assemble the image; it will tell you why OCR is unavailable instead of treating a blank transcript as an assembly failure.

### 2. Run Seamline

1. Download the source ZIP and extract it. Open **Seamline.cmd**. The first run creates a local virtual environment and installs the Python dependencies; it does not install Tesseract for you.
2. Confirm that the app says **OCR ready: eng**. Click **Choose a photo** and select `examples/sample.jpg` or your own photo.
3. In the report, press **Play** or drag the timeline slider to inspect the proposed joins. Find the recognized words under **OCR transcript**.
4. To correct a join, choose **Adjust the layout manually**. Drag fragments, rotate them with **Q / E**, and choose **Export PNG**. Back in the app, select **Run OCR on an exported PNG**.

Reports are saved locally in **Seamline Results** under your home folder. Each run keeps the annotated input, assembly frames, and OCR output.

### Command line

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe seamline.py --check-ocr --language eng
.\.venv\Scripts\python.exe seamline.py examples/sample.jpg --out result
```

Open `result/report.html` in your browser. `--min-score 24` makes joins more conservative. `--threshold 195` overrides the default detector with a grayscale brightness threshold. An installed Tesseract language code can be selected with `--language`.

## Capture tips

Start with 5–10 pieces from **one** page. Put them faceup and separate on a dark, matte surface. Shoot straight down in even light; keep the entire edge of every piece in frame. Printed text is easier for Tesseract than handwriting. Similar edges, folds, overlapping pieces, smooth shredder strips, and missing material can cause wrong matches or incomplete text.

## What was tested

The sample is a synthetic image of six shuffled fragments, with its answer key kept separate from the solver. Seamline assembled all six and recovered both printed lines on the test machine. On the nine-piece handwriting fixture, Seamline assembled a visually readable note, but Tesseract returned only a partial, error-prone transcript. The separate 25-piece handwriting test did not recover the complete note. A chronological assembly is a set of proposed joins, not proof that every placement is right.

The CLI and browser report files were checked on Linux. A Windows user reported a successful nine-fragment visual layout in an earlier build, with OCR unavailable because Tesseract had not been installed. The English Windows launcher was not run end-to-end on Windows for this release.

## Files

- `seamline.py`: segmentation, edge matching, assembly, OCR, and report export.
- `Seamline.cmd` and `launch.py`: Windows launcher and desktop picker.
- `examples/sample.jpg`: six-piece printed test photo. `examples/answer_key.png` is for comparison only.
- `examples/handwritten9.png`: optional nine-piece handwriting test.
- `examples/demo/report.html`: pre-generated English report from the printed sample.
- [ChatGPT prompt](CHATGPT_PROMPT.md): analyze a new photo without running this app.
- [Browser upload instructions and X copy](PUBLISH.md): release notes and a draft announcement.
