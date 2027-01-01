"""app2html で作った HTML に、読み込みに失敗したとき再試行する処理を加える。

使い方:
    python add_retry.py sky_crystal.html
"""

import sys
from pathlib import Path

MARK = "<!doctype html>\n"
SCRIPT = """<script>
// ファイルの取得に失敗したら、0.5 秒待って 3 回まで再試行する
const originalFetch = window.fetch.bind(window);
window.fetch = async (...args) => {
  for (let count = 0; ; count++) {
    try {
      return await originalFetch(...args);
    } catch (error) {
      if (count >= 3) throw error;
      await new Promise((resolve) => setTimeout(resolve, 500));
    }
  }
};
</script>
"""


def add_retry(path: Path) -> None:
    html = path.read_text(encoding="utf-8")
    if SCRIPT in html:
        return
    if not html.startswith(MARK):
        raise ValueError(f"想定と異なる形式の HTML である: {path}")
    path.write_text(MARK + SCRIPT + html.removeprefix(MARK), encoding="utf-8")


if __name__ == "__main__":
    for name in sys.argv[1:]:
        add_retry(Path(name))
