from pypdf import PdfReader, PdfWriter
from rich.console import Console

from meowdfer.commands.merge import merge_pdf


def test_chapter_zero_goes_into_first_volume(tmp_path):
    src, dest, vols = tmp_path / "src", tmp_path / "dest", tmp_path / "vols.txt"
    src.mkdir()
    for n in (0, 1, 2):
        writer = PdfWriter()
        writer.add_blank_page(width=10, height=10)
        writer.write(str(src / f"X Chapter {n}.pdf"))
    vols.write_text("1, 2")

    assert merge_pdf.run(str(src), str(dest), str(vols), "X", console=Console(quiet=True))
    assert len(PdfReader(str(dest / "X Volume 1.pdf")).pages) == 2
    assert len(PdfReader(str(dest / "X Volume 2.pdf")).pages) == 1
