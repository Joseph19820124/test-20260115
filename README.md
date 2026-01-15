# Google Drive API Utility

A Python utility class for interacting with Google Drive API.

## Features

- OAuth 2.0 and Service Account authentication
- Upload, download, list, search, and delete files
- Create folders
- Download entire folders recursively
- Export Google Docs to PDF/XLSX formats

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```python
from gdrive import GDrive

# OAuth authentication (default)
gd = GDrive()

# Service Account authentication
gd = GDrive(auth_type='service_account')

# Upload a file
gd.upload_file('test.txt')

# List files
files = gd.list_files()
```

## Command Line

```bash
python gdrive.py list [folder_id]
python gdrive.py upload <file> [folder_id]
```
