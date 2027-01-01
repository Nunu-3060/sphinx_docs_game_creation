"""テスト全体の準備。画面を開かずに Pyxel を初期化する。"""

import pyxel

from sky_crystal import FPS, HEIGHT, WIDTH

pyxel.init(WIDTH, HEIGHT, fps=FPS, headless=True)
