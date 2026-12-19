# Dead Feature-Flag & Stale Code Cleaner MCP

[![CI](https://github.com/nazaa-arch/dead-feature-flag-cleaner-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/dead-feature-flag-cleaner-mcp/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

Python AST & TypeScript MCP server combining deterministic dead-branch pruning with AI agent verification to clean stale feature flags and unreachable code.

Server MCP (Model Context Protocol) berbasis Python AST dan TypeScript yang menggabungkan pemangkasan cabang mati (*dead-branch pruning*) secara deterministik dengan verifikasi agen AI untuk membersihkan *feature flag* usang.

## Features / Fitur Utama

- **Deterministic Python AST Pruner (`flag_cleaner/ast_pruner.py`)**:
  - Mendeteksi pola feature flag umum: `FLAGS["flag"]`, `FLAGS.get("flag")`, `is_enabled("flag")`, `feature_enabled("flag")`, dan versi negasinya (`not ...`).
  - Memangkas blok `if / elif / else` maupun ekspresi ternary (`a if FLAGS["x"] else b`) ke cabang pemenang secara aman menggunakan `ast.NodeTransformer` dan `ast.unparse`.
- **Stdio JSON-RPC 2.0 MCP Server (`flag_cleaner/mcp_server.py`)**:
  - Mengekspos tool `scan_flags` dan `prune_flag` agar agen AI (Claude Desktop, Cursor, Antigravity, dll.) dapat memindai dan memangkas flag usang secara terstruktur.
- **TypeScript MCP Manifest & Types (`src/mcp-manifest.ts`)**:
  - Skema JSON-RPC tool manifest dan tipe TypeScript untuk integrasi klien MCP.
- **Zero External Python Dependencies**: 100% Python Standard Library.

## Installation / Instalasi

Pastikan Python 3.10+ terpasang (untuk sisi TypeScript opsional Node.js 20+).

```bash
git clone https://github.com/nazaa-arch/dead-feature-flag-cleaner-mcp.git
cd dead-feature-flag-cleaner-mcp
```

## Usage / Cara Penggunaan

### 1. CLI Mode

```bash
# Pindai semua feature flag di direktori
python -m flag_cleaner.cli scan ./path/to/code

# Pangkas flag tertentu (misal dianggap selalu True)
python -m flag_cleaner.cli prune ./app.py --flag new_checkout --value true

# Jalankan MCP stdio server
python -m flag_cleaner.cli serve
```

### 2. MCP Tools

- `scan_flags`: Memindai kode Python (string atau direktori) dan mengembalikan daftar flag beserta nomor barisnya.
- `prune_flag`: Memangkas cabang mati untuk `flag_name` tertentu berdasarkan nilai boolean `flag_value` (`true`/`false`) dan mengembalikan kode hasil refactor.

## Running Tests / Menjalankan Tes

```bash
python -m unittest discover -s tests -v
```

## License

MIT License — Copyright (c) 2026 Muhammad Naza Firmansyah
