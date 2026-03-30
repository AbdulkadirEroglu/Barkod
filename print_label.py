#!/usr/bin/env python3
"""Generate and optionally print a raw ZPL label with two centered text lines."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

DEFAULT_PRINTER_DPI = 203
DEFAULT_SIZE_MM = 100.0
DEFAULT_MARGIN_MM = 8.0
DEFAULT_OUTPUT = "label_output.zpl"
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def mm_to_pixels(value_mm: float, dpi: int) -> int:
    return round((value_mm / 25.4) * dpi)


def find_font_path() -> Path:
    for candidate in FONT_CANDIDATES:
        path = Path(candidate)
        if path.exists():
            return path
    raise FileNotFoundError("No suitable TTF font found for Unicode label rendering.")


def load_font(font_path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(font_path), size=size)


def fit_font_size(
    draw: ImageDraw.ImageDraw,
    lines: list[str],
    font_path: Path,
    max_width: int,
    max_height: int,
) -> tuple[ImageFont.FreeTypeFont, int]:
    for font_size in range(max_height, 11, -2):
        font = load_font(font_path, font_size)
        boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
        widths = [box[2] - box[0] for box in boxes]
        heights = [box[3] - box[1] for box in boxes]
        line_gap = max(8, round(font_size * 0.2))
        total_height = sum(heights) + line_gap

        if max(widths, default=0) <= max_width and total_height <= max_height:
            return font, line_gap

    return load_font(font_path, 12), 8


def create_label_image(
    line1: str,
    line2: str,
    size_mm: float,
    margin_mm: float,
    dpi: int,
) -> Image.Image:
    side_px = mm_to_pixels(size_mm, dpi)
    margin_px = mm_to_pixels(margin_mm, dpi)
    max_width = side_px - (margin_px * 2)
    max_height = side_px - (margin_px * 2)

    if max_width <= 0 or max_height <= 0:
        raise ValueError("Margins are too large for the selected label size.")

    image = Image.new("L", (side_px, side_px), 255)
    draw = ImageDraw.Draw(image)
    font_path = find_font_path()
    lines = [line1, line2]
    font, line_gap = fit_font_size(draw, lines, font_path, max_width, max_height)

    boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
    widths = [box[2] - box[0] for box in boxes]
    heights = [box[3] - box[1] for box in boxes]
    total_height = sum(heights) + line_gap
    y = round((side_px - total_height) / 2)

    for index, line in enumerate(lines):
        x = round((side_px - widths[index]) / 2)
        draw.text((x, y), line, fill=0, font=font)
        y += heights[index]
        if index == 0:
            y += line_gap

    return image


def image_to_zpl_graphic(image: Image.Image) -> tuple[str, int, int]:
    monochrome = image.convert("L").point(lambda px: 0 if px < 160 else 255, mode="1")
    width, height = monochrome.size
    bytes_per_row = (width + 7) // 8
    total_bytes = bytes_per_row * height
    pixels = monochrome.load()
    rows: list[str] = []

    for y in range(height):
        row = bytearray()
        for byte_index in range(bytes_per_row):
            current_byte = 0
            for bit in range(8):
                x = (byte_index * 8) + bit
                if x < width and pixels[x, y] == 0:
                    current_byte |= 1 << (7 - bit)
            row.append(current_byte)
        rows.append(row.hex().upper())

    return "".join(rows), bytes_per_row, total_bytes


def build_zpl(
    image: Image.Image,
    label_width: int,
    label_height: int,
    copies: int,
) -> str:
    graphic_data, bytes_per_row, total_bytes = image_to_zpl_graphic(image)
    return "\n".join(
        [
            "^XA",
            "^CI28",
            f"^PW{label_width}",
            f"^LL{label_height}",
            "^LH0,0",
            "^FO0,0",
            f"^GFA,{total_bytes},{total_bytes},{bytes_per_row},{graphic_data}",
            f"^PQ{copies}",
            "^XZ",
            "",
        ]
    )


def build_print_command(output_path: Path, printer: str | None, use_lpr: bool) -> list[str]:
    if use_lpr:
        command = ["lpr", "-o", "raw"]
        if printer:
            command.extend(["-P", printer])
    else:
        command = ["lp", "-o", "raw"]
        if printer:
            command.extend(["-d", printer])

    command.append(str(output_path))
    return command


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create and optionally print a raw ZPL label with two centered lines."
    )
    parser.add_argument("line1", help="Top centered line.")
    parser.add_argument("line2", help="Bottom centered line.")
    parser.add_argument(
        "--size-mm",
        type=float,
        default=DEFAULT_SIZE_MM,
        help="Square label size in mm. Default: 100.",
    )
    parser.add_argument(
        "--margin-mm",
        type=float,
        default=DEFAULT_MARGIN_MM,
        help="Inner margin in mm.",
    )
    parser.add_argument(
        "--printer-dpi",
        type=int,
        default=DEFAULT_PRINTER_DPI,
        help="Printer DPI used to rasterize the label. Default: 203.",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Path for the generated raw ZPL file.",
    )
    parser.add_argument(
        "--preview-output",
        default=None,
        help="Optional PNG preview path.",
    )
    parser.add_argument("--printer", help="Printer name for lp/lpr.", default=None)
    parser.add_argument(
        "-c",
        "--copies",
        type=int,
        default=1,
        help="How many labels to print.",
    )
    parser.add_argument(
        "--print",
        action="store_true",
        help="Send the generated raw ZPL straight to the printer.",
    )
    parser.add_argument(
        "--use-lpr",
        action="store_true",
        help="Use lpr instead of lp when printing.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    if args.size_mm <= 0:
        print("Label size must be greater than zero.", file=sys.stderr)
        return 1

    if args.margin_mm < 0:
        print("Margin cannot be negative.", file=sys.stderr)
        return 1

    if args.printer_dpi <= 0:
        print("Printer DPI must be greater than zero.", file=sys.stderr)
        return 1

    if args.copies <= 0:
        print("Copies must be at least 1.", file=sys.stderr)
        return 1

    output_path = Path(args.output).expanduser().resolve()

    try:
        image = create_label_image(
            line1=args.line1,
            line2=args.line2,
            size_mm=args.size_mm,
            margin_mm=args.margin_mm,
            dpi=args.printer_dpi,
        )
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    label_width, label_height = image.size
    zpl = build_zpl(
        image=image,
        label_width=label_width,
        label_height=label_height,
        copies=args.copies,
    )
    output_path.write_text(zpl, encoding="ascii")
    print(f"Saved raw label to {output_path}")

    if args.preview_output:
        preview_path = Path(args.preview_output).expanduser().resolve()
        image.save(preview_path, format="PNG")
        print(f"Saved preview image to {preview_path}")

    if not args.print:
        return 0

    print_tool = "lpr" if args.use_lpr else "lp"
    if shutil.which(print_tool) is None:
        print(f"{print_tool} is not available on this machine.", file=sys.stderr)
        return 1

    command = build_print_command(
        output_path=output_path,
        printer=args.printer,
        use_lpr=args.use_lpr,
    )
    result = subprocess.run(command, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        print(result.stderr.strip() or "Printing failed.", file=sys.stderr)
        return result.returncode

    if result.stdout.strip():
        print(result.stdout.strip())
    else:
        print("Raw print job sent.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
