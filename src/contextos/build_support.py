"""Include the canonical skill assets in wheel builds without source duplication."""
from pathlib import Path
from setuptools.command.build_py import build_py

class BuildPy(build_py):
    def run(self):
        super().run()
        root = Path(__file__).resolve().parents[2] / "skill"
        for source in root.rglob("*"):
            if source.is_file() and source.suffix in {".md", ".yaml", ".json", ".sql", ".py"}:
                target = Path(self.build_lib) / "contextos/data/skill" / source.relative_to(root)
                self.mkpath(str(target.parent))
                self.copy_file(str(source), str(target))
