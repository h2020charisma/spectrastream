"""Render USER_GUIDE.md into a static site for GitHub Pages.

Run by ``.github/workflows/pages.yml``, which provides the ``markdown``
package through ``uv run --with``. It is deliberately not a project
dependency: this script is the only thing that needs it.
"""

from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "USER_GUIDE.md"
SITE = ROOT / "_site"

PAGE = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>SpectraStream — User Guide</title>
    <style>
      :root {
        color-scheme: light dark;
        --fg: #1f2328;
        --muted: #59636e;
        --bg: #ffffff;
        --code-bg: #f6f8fa;
        --rule: #d1d9e0;
        --link: #0969da;
      }
      @media (prefers-color-scheme: dark) {
        :root {
          --fg: #f0f5fa;
          --muted: #9198a1;
          --bg: #0d1117;
          --code-bg: #151b23;
          --rule: #3d444d;
          --link: #4493f8;
        }
      }
      body {
        font: 16px/1.65 -apple-system, "Segoe UI", Roboto, Helvetica,
          Arial, sans-serif;
        color: var(--fg);
        background: var(--bg);
        margin: 0 auto;
        max-width: 46rem;
        padding: 2.5rem 1.25rem 5rem;
      }
      a {
        color: var(--link);
      }
      h1,
      h2,
      h3 {
        line-height: 1.25;
        margin-top: 2.25rem;
      }
      h2 {
        border-bottom: 1px solid var(--rule);
        padding-bottom: 0.3rem;
      }
      code {
        background: var(--code-bg);
        border-radius: 4px;
        font: 0.87em ui-monospace, "Cascadia Mono", Consolas, monospace;
        padding: 0.15em 0.35em;
      }
      blockquote {
        border-left: 4px solid var(--rule);
        color: var(--muted);
        margin: 1rem 0;
        padding: 0.2rem 1rem;
      }
      table {
        border-collapse: collapse;
        display: block;
        overflow-x: auto;
        width: 100%;
      }
      th,
      td {
        border: 1px solid var(--rule);
        padding: 0.4rem 0.7rem;
        text-align: left;
      }
      th {
        background: var(--code-bg);
      }
      hr {
        border: 0;
        border-top: 1px solid var(--rule);
        margin: 2.5rem 0;
      }
      footer {
        color: var(--muted);
        font-size: 0.85em;
        margin-top: 3rem;
      }
    </style>
  </head>
  <body>
@@BODY@@
    <footer>
      SpectraStream · <a href="https://spectra.adma.ai/stream/">Open the
      app</a> · <a href="https://github.com/h2020charisma/spectrastream">
      Repository</a>
    </footer>
  </body>
</html>
"""


def build() -> Path:
    """Render the guide and return the site directory."""
    if not SOURCE.exists():  # pragma: no cover - guards a renamed guide
        raise SystemExit(f"user guide not found: {SOURCE}")
    body = markdown.markdown(
        SOURCE.read_text(encoding="utf-8"),
        extensions=["extra", "sane_lists"],
    )
    SITE.mkdir(exist_ok=True)
    index = SITE / "index.html"
    index.write_text(PAGE.replace("@@BODY@@", body), encoding="utf-8")
    return index


if __name__ == "__main__":
    print(f"built {build()}")
