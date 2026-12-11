"""Regression checks for the approved Transform identity exports."""

from pathlib import Path
from xml.etree import ElementTree

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "localconvert" / "assets"
PATHS = (
    "M16 28H35L57 50L35 72H16L38 50Z",
    "M43 28H62L84 50L62 72H43L65 50Z",
)


def svg_nodes(filename: str) -> tuple[ElementTree.Element, list[ElementTree.Element]]:
    root = ElementTree.parse(ASSETS / filename).getroot()
    return root, list(root)


def test_official_color_masters_keep_approved_geometry() -> None:
    expected = {
        "localconvert.svg": ("#202026", "#F4F4F5", "#A99AF8"),
        "localconvert-light.svg": ("#F1F0F5", "#282631", "#6954C5"),
    }
    for filename, (background, first, second) in expected.items():
        root, children = svg_nodes(filename)
        assert root.attrib == {
            "width": "256",
            "height": "256",
            "viewBox": "0 0 100 100",
        }
        assert children[0].attrib == {
            "width": "100",
            "height": "100",
            "rx": "24",
            "fill": background,
        }
        assert [node.attrib["d"] for node in children[1:]] == list(PATHS)
        assert [node.attrib["fill"] for node in children[1:]] == [first, second]


def test_monochrome_masters_keep_approved_geometry_and_transparency() -> None:
    root, children = svg_nodes("localconvert-mono.svg")
    assert root.attrib == {"width": "256", "height": "256", "viewBox": "0 0 100 100"}
    assert len(children) == 1
    assert children[0].attrib == {
        "d": f"{PATHS[0]} {PATHS[1]}",
        "fill": "#F4F4F5",
    }

    _, dark_children = svg_nodes("localconvert-mono-dark.svg")
    assert dark_children[0].attrib == {"d": f"{PATHS[0]} {PATHS[1]}", "fill": "#282631"}


def test_prototypes_use_the_official_transform_paths() -> None:
    namespace = "{http://www.w3.org/2000/svg}"
    for name in ("variant-a.svg", "variant-b.svg"):
        root = ElementTree.parse(ROOT / "docs" / "prototypes" / "v2.0" / name).getroot()
        marks = [
            node for node in root.iter(f"{namespace}svg") if node.get("viewBox") == "0 0 100 100"
        ]
        assert len(marks) == 1
        assert [node.get("d") for node in list(marks[0])[1:]] == list(PATHS)


def test_png_wordmark_and_ico_exports_have_expected_sizes() -> None:
    sizes = (16, 24, 32, 48, 64, 128, 256)
    for name in (
        "localconvert.png",
        "localconvert-light.png",
        "localconvert-mono.png",
        "localconvert-mono-dark.png",
    ):
        with Image.open(ASSETS / name) as image:
            assert image.size == (256, 256)
    for name in ("localconvert-wordmark.png", "localconvert-wordmark-dark.png"):
        with Image.open(ASSETS / name) as image:
            assert image.size == (1240, 240)
    with Image.open(ASSETS / "localconvert.ico") as icon:
        assert {(size, size) for size in sizes} <= set(icon.info["sizes"])


def test_spin_arrows_have_theme_specific_visible_pixels() -> None:
    for mode in ("dark", "light"):
        for direction in ("up", "down"):
            with Image.open(ASSETS / f"localconvert-spin-{direction}-{mode}.png") as arrow:
                assert arrow.size == (8, 6)
                assert arrow.getchannel("A").getbbox() is not None
