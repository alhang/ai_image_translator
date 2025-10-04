# Text in Image Translator with Google Vision & Translate API

## Purpose
This project automates the process of translating untranslated text in images into a chosen language.  
It detects text within images, translates it into the target language, and overlays the translated text back onto the original image while preserving layout and readability.

I originally made this for translating mulitple pages of manga at once, since google translate doesn't do that.

---

## Tech
- **[Google Cloud Vision API](https://cloud.google.com/vision/)**  
  Detects and extracts text from images, including bounding boxes for each word.  
- **[Google Cloud Translation API (v2)](https://cloud.google.com/translate/docs/reference/rest/v2/translate)**  
  Translates extracted text into the target language.  
- **[Pillow (PIL fork)](https://pillow.readthedocs.io/)**  
  Handles image editing, text rendering, and overlaying translations on top of the original manga panels.  

---

## How to Use

### 1. Prerequisites
- Python **3.8+**
- A **Google Cloud Project** with:
  - Vision API enabled
  - Translation API enabled
  - A service account JSON key downloaded (`google_credentials.json`)
- Required Python libraries:
  ```bash
  pip install google-cloud-vision google-cloud-translate pillow
  ```

### 2. Setup
1. Place your service account JSON file in the project root as:
   ```
   ./google_credentials.json
   ```
2. Ensure you have a suitable font (e.g., `DejaVuSans-Bold.ttf`) in a `dejavu-sans/` folder.  

### 3. Running the Script
Run:
```bash
python3 image_translator_replacer.py
```
The program will prompt you to enter the **input folder path** containing images.  

### 4. Supported Image Formats
- `.png`
- `.jpg` / `.jpeg`
- `.webp`

---

## 🔧 Configuration
Inside the script, you can adjust:
- **Target language:**  
  Default is English (`en`), but can be changed in:
  ```python
  process_folder(..., target_language="en")
  ```
  Example: `"es"` for Spanish, `"fr"` for French, `"de"` for German.
- **Font size and minimum size**  
  Adjust values passed to `process_folder()`:
  ```python
  font_size=35, min_font_size=35
  ```
- **Background opacity for text**  
  Can be modified in `overlay_translated_text()` via `text_bg_opacity`.

---

## Notes
- Translation accuracy depends on **Google Translate**. 
- The bounding-box grouping may require tweaking for different text layouts.  
