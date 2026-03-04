---
name: ocr-handler
description: Extract text from images and PDFs using EasyOCR. Supports Korean/English and business info extraction.
metadata: { "openclaw": { "emoji": "👁️", "requires": { "bins": ["pdftotext", "pdftoppm", "python3"] } } }
user-invocable: true
---

# OCR Handler

A CLI tool for OCR analysis of files like receipts. Available as an OpenClaw skill.
Locally managed OCR skill for CoXlab workflows.

## Usage

```bash
# Process an image
{baseDir}/process.py /path/to/image.png

# Process a PDF (First page)
{baseDir}/process.py /path/to/document.pdf
```

## Features

- **PDF Support**: Extract embedded text or perform OCR on the first page.
- **Advanced OCR**: High-quality text extraction via EasyOCR (Korean + English).
- **Business Info Extraction**: Automatically detects Korean business registration numbers and seller names.
- **Auto-Cropping**: Intelligent document detection and cropping using OpenCV.
- **Classification**: Categorizes content (Receipt/Invoice, Meeting Notes, Code Snippet).
